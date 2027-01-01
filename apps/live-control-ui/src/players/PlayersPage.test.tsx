import {StrictMode} from "react";
import * as live from "../api/liveApi";
import {fireEvent,render,screen,waitFor,within} from "@testing-library/react";
import {it,expect,vi} from "vitest";
import {Players} from "./PlayersPage";
import {Changes,CharacterSheet} from "./SheetView";
import {fromFields} from "./importSheet";
import {Spells} from "./Spells";
import {roster,type Catalog,type SlotCapacity} from "./api";
vi.mock("pdfjs-dist",()=>({GlobalWorkerOptions:{},getDocument:()=>({promise:Promise.resolve({numPages:1,getPage:async()=>{throw Error("unavailable");}}),destroy:async()=>{}})}));
vi.mock("./api",async original=>({...await original<typeof import("./api")>(),api:vi.fn(async()=>Response.json({campaign:"",campaigns:[],items:[],can_review:true})),roster:vi.fn(),readingInventory:vi.fn(),acceptReading:vi.fn(),readCharacter:vi.fn().mockImplementation(async(_w,_c,_s,preview)=>preview?{base:"auto",reading:comparison(2,"Signals"),exceptions:[]}:null),original:vi.fn(),save:vi.fn()}));

const records=[5,5,4].map((level,i)=>({pc_id:"one",revision:3-i,operation_id:"op"+i,digest:"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  created_at:"2026-09-15",sheet:{...fromFields([]),name:"Scout",player:"Morgan",level,max_hp:30-i}}));
const data:Catalog={native_world_id:"space",graph_revision:"r",binding_version:1,can_create:true,
  sheets:records.slice(0,1),characters:[{id:"one",name:"Scout"}]};

it("returns keyboard focus to Add player after the catalog load and dialog close",async()=>{
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(roster).mockResolvedValueOnce({...data,graph_revision:null,sheets:[]})
    .mockResolvedValueOnce({...data,sheets:[]});
  render(<Players world="test" name="Demo"/>);
  const add=await screen.findByRole("button",{name:/Add player/});
  await waitFor(()=>expect(add).toBeEnabled());
  add.focus();
  fireEvent.click(add);
  const close=await screen.findByLabelText("Close");
  close.focus();
  fireEvent.click(close);
  await waitFor(()=>expect(add).toHaveFocus());
});

it("keeps same-level revisions distinct, compares history and restores current",async()=>{
  vi.mocked(roster).mockResolvedValueOnce(data).mockResolvedValueOnce({...data,sheets:records});
  render(<Players world="test" name="Demo"/>);
  await screen.findByRole("heading",{name:"Scout"});
  expect(screen.getByText("Inventory").parentElement).not.toHaveAttribute("open");
  const history=screen.getByText("Level history");
  expect(history).toHaveAttribute("aria-expanded","false");
  const party=screen.getByText("Party roster");
  fireEvent.click(party);
  fireEvent.click(history);
  expect(party).toHaveAttribute("aria-expanded","false");
  fireEvent.click(screen.getByRole("button",{name:/Level 5.*v2/}));
  expect(history).toHaveFocus();
  fireEvent.click(history);
  expect(screen.queryByText("Edit sheet")).toBeNull();
  expect(screen.getByText(/Upload new sheet/)).toBeDisabled();
  fireEvent.click(screen.getByText("Compare with current"));
  expect(screen.getByText(/29 → 30/)).toBeTruthy();
  await screen.findByText(/Accept readings for both revisions/);
  fireEvent.click(screen.getByText("Back to current"));
  expect(screen.getByText("Edit sheet")).toBeTruthy();
  fireEvent.click(screen.getByText("Party roster"));
  fireEvent.change(screen.getByLabelText("Search party"),{target:{value:"Morgan"}});
  expect(screen.getByRole("button",{name:/Scout/})).toBeTruthy();
  await screen.findByText("Beacon");
});

it("requires explicit catalog review in older Worlds",async()=>{
  vi.mocked(roster).mockResolvedValueOnce({...data,can_create:false,sheets:[]});
  render(<Players world="test" name="Demo"/>);
  expect(await screen.findByText("Review World update")).toBeTruthy();
  expect(screen.getByText(/Add player/)).toBeDisabled();
});

it("allows correction of invalid input but freezes an uncertain save for exact retry",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  const proto=HTMLDialogElement.prototype;
  Object.assign(proto,{showModal:vi.fn(),close:vi.fn()});
  vi.spyOn(api,"original").mockResolvedValue(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const write=vi.spyOn(api,"save").mockRejectedValueOnce(new api.InvalidSheet("Fix values"))
    .mockRejectedValueOnce(Error("Uncertain"))
    .mockRejectedValueOnce(new api.InvalidSheet("Worker unavailable")).mockResolvedValueOnce(records[0]);
  const done=vi.fn();
  const {unmount}=render(<SheetReview mode="correct" world="test" catalog={data} prior={records[0]} close={vi.fn()} done={done}/>);
  fireEvent.click(await screen.findByText("Save new version"));
  await screen.findByText("Fix values");
  const name=screen.getByLabelText("Character *");
  expect(name).toBeEnabled();
  fireEvent.change(name,{target:{value:"Scout edited"}});
  fireEvent.click(screen.getByText("Save new version"));
  await screen.findByText("Uncertain");
  expect(name).toBeDisabled();
  fireEvent.click(screen.getByText("Retry save"));
  await screen.findByText("Worker unavailable");
  expect(name).toBeDisabled();
  expect(write.mock.calls[2][1]).toBe(write.mock.calls[1][1]);
  fireEvent.click(screen.getByText("Retry save"));
  expect(write.mock.calls[3][1]).toBe(write.mock.calls[1][1]);
  unmount();
  Reflect.deleteProperty(proto,"showModal");Reflect.deleteProperty(proto,"close");
});


it("prepares a new World once, retries failures and still requires profile review",async()=>{
  const init=vi.spyOn(live,"initializeWorldGraph").mockRejectedValueOnce(Error("Preparation failed"))
    .mockResolvedValue({} as Awaited<ReturnType<typeof live.initializeWorldGraph>>);
  const before=vi.mocked(roster).mock.calls.length;
  try{
    vi.mocked(roster).mockResolvedValueOnce({...data,sheets:[],can_create:false});
    render(<StrictMode><Players world="new" name="Demo" provisioning/></StrictMode>);
    expect(await screen.findByRole("alert")).toHaveTextContent("Preparation failed");
    expect(init).toHaveBeenCalledTimes(1);
    expect(init).toHaveBeenCalledWith("new");
    expect(roster).toHaveBeenCalledTimes(before);
    fireEvent.click(screen.getByText("Retry"));
    expect(await screen.findByText("Review World update")).toBeEnabled();
    expect(init).toHaveBeenCalledTimes(2);
    expect(roster).toHaveBeenCalledTimes(before+1);
  }finally{init.mockRestore();}
});

it("ignores a late source error after switching revisions and retries a failed action read",async()=>{
  const {SheetActions}=await import("./SheetActions");
  const api=await import("./api");
  const pdf=await import("pdfjs-dist");
  let rejectOld!:(e:Error)=>void;
  vi.mocked(api.original).mockImplementationOnce(()=>new Promise((_,reject)=>{rejectOld=reject;}))
    .mockRejectedValueOnce(Error("offline")).mockResolvedValueOnce(Object.assign(new File([],"pc.pdf"),{arrayBuffer:async()=>new ArrayBuffer(0)}));
  const task={promise:Promise.resolve({numPages:1,getPage:async()=>({getAnnotations:async()=>[{fieldName:"Actions1",fieldValue:"Parry"}]})}),destroy:async()=>{}};
  const spy=vi.spyOn(pdf,"getDocument").mockReturnValue(task as unknown as ReturnType<typeof pdf.getDocument>);
  try{
    const page=render(<SheetActions world="test" record={records[0]}/>);
    page.rerender(<SheetActions world="test" record={records[1]}/>);
    fireEvent.click(await screen.findByText("Retry actions"));
    await screen.findByText("Parry");
    rejectOld(Error("late"));
    await Promise.resolve();
    expect(screen.queryByText("Retry actions")).toBeNull();
    expect(api.original).toHaveBeenLastCalledWith("test",records[1]);
  }finally{spy.mockRestore();}
});

it("opens first revisions without history or graph discovery and checks binding before edits",async()=>{
  const list={...data,graph_revision:null,can_create:null,sheets:[{...records[0],revision:1}]};
  const calls=vi.mocked(roster).mockClear().mockResolvedValueOnce(list)
    .mockResolvedValueOnce({...data,binding_version:2});
  render(<Players world="test" name="Demo"/>);
  await screen.findByRole("heading",{name:"Scout"});
  expect(calls).toHaveBeenCalledTimes(1);
  expect(screen.queryByText("Review World update")).toBeNull();
  fireEvent.click(screen.getByText("Edit sheet"));
  expect(await screen.findByRole("alert")).toHaveTextContent("World or sheet changed");
  expect(calls).toHaveBeenLastCalledWith("test",undefined,true);
});

it("rejects a rebound World between roster and history",async()=>{
  vi.mocked(roster).mockResolvedValueOnce(data).mockResolvedValueOnce({...data,native_world_id:"other",sheets:records});
  render(<Players world="test" name="Demo"/>);
  expect(await screen.findByRole("alert")).toHaveTextContent("World changed");
  expect(screen.queryByText("Edit sheet")).toBeNull();
});

it("keeps the current revision selected during edit discovery",async()=>{
  const fast={...data,graph_revision:null,can_create:null};
  vi.mocked(roster).mockResolvedValueOnce(fast).mockResolvedValueOnce({...fast,sheets:records})
    .mockReturnValueOnce(new Promise<Catalog>(()=>{}));
  render(<Players world="test" name="Demo"/>);
  fireEvent.click(await screen.findByText("Edit sheet"));
  fireEvent.click(screen.getByText("Level history"));
  expect(screen.getByText("Compare previous level")).toBeDisabled();
  expect(screen.getByRole("button",{name:/Level 5.*v2/})).toBeDisabled();
});

it("keeps a 995 KB PDF below one MiB with escaped multiline metadata",async()=>{
  const {sheetUpload}=await import("./api");
  const bytes=new Uint8Array(995000);
  bytes.set([37,80,68,70,45,10,0,255]);
  const pdf=new File([bytes],"test.pdf");
  const meta={name:"Écho",notes:"one\ntwo"};
  const body=sheetUpload(meta,pdf);
  const line=new TextEncoder().encode(JSON.stringify(meta)+"\n");
  expect(body.size).toBe(line.length+bytes.length);
  expect(body.size).toBeLessThan(1024*1024);
  const sent=await new Promise<Uint8Array>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(new Uint8Array(reader.result as ArrayBuffer));
    reader.onerror=()=>reject(reader.error);
    reader.readAsArrayBuffer(body);
  });
  expect(line.every((value,i)=>sent[i]===value)).toBe(true);
  expect(bytes.every((value,i)=>sent[line.length+i]===value)).toBe(true);
});

it("shows the accepted occurrence status inside the expanded spell",async()=>{
  const {CharacterReader}=await import("./CharacterReader");
  const api=await import("./api");
  vi.mocked(api.readCharacter).mockResolvedValueOnce({
    base:"base",exceptions:[],capabilities:{s:"bound"},reading:{
      evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:2,sha256:"test"},
        spans:[{id:"s",page:2,text:"Bless",locator:{field:"spellName1"}}]},
      interpretation:{version:"v",review:"accepted",links:[],unresolved:[],entries:[]},
      view:{groups:[]}
    }});
  render(<CharacterReader world="test" catalog={data} record={records[0]}/>);
  fireEvent.click(await screen.findByText("Bless"));
  expect(await screen.findByText(/Sheet match/)).toBeVisible();
  expect(vi.mocked(api.readCharacter).mock.calls.at(-1)?.[6]).toBe(true);
});

it("reads a reviewed sheet without PDF downloads and suppresses stale failures",async()=>{
  const {CharacterReader}=await import("./CharacterReader");
  const api=await import("./api");
  const original=vi.mocked(api.original).mockClear();
  let reject!:(e:Error)=>void;
  vi.mocked(api.readCharacter).mockImplementationOnce(()=>new Promise((_,fail)=>{reject=fail;}))
    .mockResolvedValueOnce(null).mockRejectedValueOnce(Error("offline")).mockResolvedValueOnce({
      base:"base",exceptions:[],reading:{
        evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:2,sha256:"test"},
          spans:[{id:"a",page:2,text:"🌙\nGlow • 0 / Day\nLight the path.",locator:{field:"Lamps"}}]},
        interpretation:{version:"v",review:"accepted",links:[],unresolved:[{reason:"Repeated label",refs:["a"],candidates:["x"]}],entries:[
          {id:"x",label:"Glow",roles:["passage"],facts:[{key:"printed_usage",printed:"0 / Day",state:"known"}],
            refs:[["a",2,32]]}]},
        view:{groups:[{id:"g",layout:"rows",label:"Lamps",entries:["x"]}]}
      }});
  const view=render(<CharacterReader world="test" catalog={data} record={records[0]}/>);
  await Promise.resolve();
  view.rerender(<CharacterReader world="test" catalog={data} record={records[1]}/>);
  fireEvent.click(await screen.findByText("Retry reading"));
  expect((await screen.findByText("Glow")).tagName).toBe("B");
  expect(screen.queryByText(/Printed limits don’t track|Check against the printed sheet/)).toBeNull();
  expect(screen.queryByText("Repeated label")).toBeNull();
  fireEvent.click(screen.getByText("Source notes · 1"));
  expect(await screen.findByText("Repeated label")).toBeVisible();
  expect(screen.getByText("Glow").parentElement).toHaveTextContent("Glow · 0 / Day");
  expect(screen.getByText("Light the path.")).toBeVisible();
  reject(Error("stale"));
  await Promise.resolve();
  expect(screen.queryByText("stale")).toBeNull();
  expect(original).not.toHaveBeenCalled();
});

it("shows roster values during a switch but waits for history before allowing combat",async()=>{
  const next={...records[0],pc_id:"two",operation_id:"another",sheet:{...records[0].sheet,name:"Vale"}};
  const list={...data,sheets:[records[0],next]};
  let reject!:(error:Error)=>void;
  vi.mocked(roster).mockResolvedValueOnce(list).mockResolvedValueOnce({...data,sheets:records})
    .mockImplementationOnce(()=>new Promise((_,fail)=>{reject=fail;}));
  render(<Players world="test" name="Demo"/>);
  await screen.findByRole("heading",{name:"Scout"});
  const party=screen.getByText("Party roster");
  fireEvent.click(party);
  fireEvent.keyDown(screen.getByLabelText("Search party"),{key:"Escape"});
  expect(party).toHaveFocus();
  fireEvent.click(party);
  fireEvent.click(await screen.findByRole("button",{name:/Vale/}));
  expect(party).toHaveAttribute("aria-expanded","false");
  expect(screen.getByRole("heading",{name:"Vale"})).toBeVisible();
  expect(screen.queryByText("Add to combat")).toBeNull();
  reject(Error("History unavailable"));
  expect(await screen.findByRole("alert")).toHaveTextContent("History unavailable");
  expect(screen.getByRole("heading",{name:"Scout"})).toBeVisible();
  await screen.findByText("Beacon");
  vi.mocked(roster).mockResolvedValueOnce(list).mockResolvedValueOnce({...list,sheets:[next]});
  fireEvent.click(screen.getByText("Retry"));
  await screen.findByRole("heading",{name:"Vale"});
  expect(roster).toHaveBeenLastCalledWith("test","two");
  await screen.findByText("Beacon");
});

it("opens reviewed links on collections and options and separates assertions from quotations",async()=>{
  const {ReadingView}=await import("./Reading");
  const names=["Signals","Beacon","Flint"];
  render(<ReadingView exceptions={[]} decisions={[{changes:[
    {change:{kind:"relation",target:"a"},assertion:"Adjusted cost"},
    {change:{kind:"relation",target:"d"},assertion:"My prerequisite"},
    {change:{kind:"relation",target:"b"},assertion:"Old rule"},
  ]},{changes:[{change:{kind:"relation",target:"b"},assertion:null}]}]} reading={{
    evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:2,sha256:"test"},
      spans:names.map(id=>({id,page:1,text:id,locator:{field:id}}))},
    interpretation:{version:"v",review:"accepted",unresolved:[],entries:names.map((id,i)=>({
      id,label:id,roles:[["collection","option","resource"][i]],refs:[[id,0,id.length]],facts:[],
    })),links:[
      {id:"c",from:"Signals",to:"Beacon",kind:"contains",facts:[]},
      {id:"a",from:"Beacon",to:"Flint",kind:"spends",facts:[{key:"amount",value:2,state:"known",printed:"Use Flint."}]},
      {id:"d",from:"Beacon",to:"Flint",kind:"requires",facts:[]},
      {id:"b",from:"Signals",to:"Flint",kind:"restores",facts:["amount","trigger"].map((key,i)=>({
        key,value:i?"sunset":1,state:"known",printed:"Restore 1 at sunset.",
      }))},
    ]},view:{groups:[{id:"g",layout:"list",label:"Signals",entries:["Beacon"]}]}
  }}/>);
  fireEvent.click(screen.getByText("Beacon"));
  fireEvent.click(screen.getByText("Beacon spends Flint"));
  expect(await screen.findByText("amount · 2")).toBeVisible();
  expect(screen.getByText("Owner supplied · Adjusted cost")).toBeVisible();
  fireEvent.click(screen.getByText("Beacon requires Flint"));
  expect(await screen.findByText("Owner supplied · My prerequisite")).toBeVisible();
  fireEvent.click(screen.getByText("Signals"));
  fireEvent.click(within(screen.getByText("Signals").closest("details")!).getByText("Signals restores Flint"));
  expect(await screen.findByText("trigger · sunset")).toBeVisible();
  expect(screen.queryByText(/Old rule/)).toBeNull();
  expect(screen.getAllByText("Restore 1 at sunset.")).toHaveLength(1);
});

it("retries an unconfirmed correction with the same base, version and operation",async()=>{
  const {ReadingReview}=await import("./ReadingReview");
  const api=await import("./api");
  const reload=vi.fn();
  const accept=vi.mocked(api.acceptReading).mockRejectedValueOnce(Error("timeout")).mockResolvedValueOnce();
  render(<ReadingReview world="test" catalog={data} record={records[1]} reload={reload}
    data={{base:"same",exceptions:[],reading:{
      evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:2,sha256:"test"},
        spans:[{id:"a",page:2,text:"Glow",locator:{field:"Lamps"}}]},
      interpretation:{version:"v",review:"accepted",links:[],unresolved:[],entries:[
        {id:"x",label:"Glow",roles:["passage"],facts:[],refs:[["a",0,4]]}]},
      view:{groups:[]}
    }}}/>);
  fireEvent.click(screen.getByText("Correct reading"));
  fireEvent.change(screen.getByLabelText("Entry"),{target:{value:"x"}});
  fireEvent.change(screen.getByLabelText("New label"),{target:{value:"Glimmer"}});
  fireEvent.change(screen.getByLabelText("Owner note"),{target:{value:"Preferred name"}});
  fireEvent.click(screen.getByText("Save correction"));
  fireEvent.click(await screen.findByText("Retry same save"));
  await waitFor(()=>expect(reload).toHaveBeenCalledWith(false));
  expect(accept.mock.calls[1][1]).toBe(accept.mock.calls[0][1]);
  expect(accept.mock.calls[0][1]).toMatchObject({expected:"v",base:"same",revision:2,pc_id:"one",
    changes:[{change:{kind:"label",target:"x",replacement:"Glimmer"},assertion:"Preferred name"}]});
  expect(reload).toHaveBeenCalledWith(false);
});

it("can add a shared resource link with an owner-scoped ID when accepting a draft",async()=>{
  const {ReadingReview}=await import("./ReadingReview");
  const api=await import("./api");
  const reload=vi.fn();
  const accept=vi.mocked(api.acceptReading).mockClear().mockResolvedValueOnce();
  const ids=["Flare","Light"];
  render(<ReadingReview world="test" catalog={data} record={records[1]} reload={reload}
    data={{base:"same",exceptions:[],reading:{
      evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:2,sha256:"test"},
        spans:ids.map(id=>({id,page:2,text:id,locator:{field:"Lamps"}}))},
      interpretation:{version:"v",review:"draft",links:[],unresolved:[],entries:ids.map(id=>({
        id,label:id,roles:["passage"],facts:[],refs:[[id,0,5]]}))},
      view:{groups:[]}
    }}}/>);
  fireEvent.click(screen.getByText("Correct and accept reading"));
  for(const [label,value] of [["Correction","add"],["Entry","Flare"],["Related entry","Light"],["Amount","1"],["Owner note","Shared pool"]])
    fireEvent.change(screen.getByLabelText(label),{target:{value}});
  fireEvent.click(screen.getByText("Accept with correction"));
  await waitFor(()=>expect(reload).toHaveBeenCalledWith(false));
  expect(accept.mock.calls[0][1]).toMatchObject({expected:null,changes:[{change:{
    kind:"relation",target:expect.stringMatching(/^owner-/),origin:"Flare",destination:"Light",relationship:"spends",amount:"1",
  }}]});
});

it("drops an edit on version change and distinguishes two recoveries with the same citation",async()=>{
  const {CharacterReader}=await import("./CharacterReader");
  const api=await import("./api");
  const ids=["Torch","Spark"];
  const reading=(version:string):import("./api").SavedReading=>({base:"base",exceptions:[],reading:{
    evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:2,sha256:"test"},
      spans:ids.map(id=>({id,page:2,text:id,locator:{field:"Lamps"}}))},
    interpretation:{version,review:"accepted",unresolved:[],entries:ids.map(id=>({
      id,label:id,roles:["passage"],facts:[],refs:[[id,0,5]]})),
      links:[1,2].map(value=>({id:"owner-"+value,from:"Torch",to:"Spark",kind:"restores",
        facts:[{key:"amount",value,state:"known",printed:"Recovery table"}]}))},
    view:{groups:[]}
  }});
  vi.mocked(api.readCharacter).mockResolvedValueOnce(reading("first")).mockResolvedValueOnce(reading("next"));
  const page=render(<CharacterReader world="test" catalog={data} record={records[1]}/>);
  fireEvent.click(await screen.findByText("Correct reading"));
  fireEvent.change(screen.getByLabelText("Correction"),{target:{value:"remove"}});
  for(const i of [1,2])expect(screen.getByRole("option",{name:new RegExp("amount "+i+" · owner-"+i)})).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Owner note"),{target:{value:"old note"}});
  page.rerender(<CharacterReader world="test" catalog={{...data}} record={records[1]}/>);
  await waitFor(()=>expect(screen.getByLabelText("Owner note")).toHaveValue(""));
  expect(screen.getByLabelText("Correction")).toHaveValue("label");
});

it("reports the saved revision when reading acceptance is cancelled without repeating the sheet save",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  const proto=HTMLDialogElement.prototype;
  Object.assign(proto,{showModal:vi.fn(),close:vi.fn()});
  const pdf=Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)});
  vi.mocked(api.original).mockResolvedValueOnce(pdf);
  const write=vi.mocked(api.save).mockClear().mockResolvedValueOnce(records[0]);
  const preview=vi.spyOn(api,"previewUpload").mockResolvedValueOnce({exceptions:[],reading:{
    evidence:{source:{managed_world:"test",native_world:"space",pc:"draft",revision:null,sha256:"test"},
      spans:[{id:"a",page:1,text:"Flare",locator:{field:"Actions"}}]},
    interpretation:{review:"draft",entries:[],version:"draft",links:[],unresolved:[]},view:{groups:[]},
  }});
  const accept=vi.spyOn(api,"acceptUpload").mockImplementationOnce(()=>new Promise<void>(()=>{}));
  const done=vi.fn();
  const page=render(<SheetReview mode="correct" world="test" catalog={data} prior={records[1]} close={vi.fn()} done={done}/>);
  try{
    fireEvent.click(await screen.findByText("Preview actions & features"));
    const box=await screen.findByLabelText("Accept this reading when saving the sheet");
    expect(box).not.toBeChecked();
    fireEvent.click(box);
    fireEvent.click(screen.getByText("Save new version"));
    fireEvent.click(await screen.findByLabelText("Cancel reading"));
    await waitFor(()=>expect(done).toHaveBeenCalledWith(records[0],expect.stringContaining("Reading unconfirmed")));
    expect(write).toHaveBeenCalledTimes(1);
    expect(accept).toHaveBeenCalledTimes(1);
  }finally{
    page.unmount();preview.mockRestore();accept.mockRestore();
    Reflect.deleteProperty(proto,"showModal");Reflect.deleteProperty(proto,"close");
  }
});

it("accepts only reviewed matching content after assignment of a real revision",async()=>{
  const api=await vi.importActual<typeof import("./api")>("./api");
  const fetch=vi.spyOn(live,"authenticatedApiFetch");
  const source={managed_world:"test",native_world:"space",pc:"one",revision:3,sha256:records[0].digest};
  const preview={binding_version:1,exceptions:[],reading:{
    evidence:{source:{...source,pc:"draft",revision:null},spans:[{id:"a",page:1,text:"Flare",locator:{field:"Actions"}}]},
    interpretation:{review:"draft",entries:[],version:"draft",links:[],unresolved:[]},view:{groups:[]},
  }};
  const stored={...preview,base:"pinned",reading:{...preview.reading,evidence:{...preview.reading.evidence,source},
    interpretation:{...preview.reading.interpretation,version:"new"}}};
  function reply(body:unknown){
    fetch.mockResolvedValueOnce({response:Response.json(body),csrf:null,requestEpoch:1});
  }
  try{
    reply(preview);
    const result=await api.previewUpload("test",data,new File([],"sample.pdf"));
    reply(stored);reply({});
    await api.acceptUpload("test",data,records[0],result);
    expect(JSON.parse(String(fetch.mock.calls.at(-1)?.[1]?.body))).toMatchObject({base:"pinned",revision:3,expected:null});
    reply({...stored,exceptions:[{reason:"Changed"}]});
    await expect(api.acceptUpload("test",data,records[0],result)).rejects.toThrow("Reading changed");
    await expect(api.acceptUpload("test",data,{...records[0],digest:"different"},result)).rejects.toThrow("Source changed");
    expect(fetch.mock.calls.filter(([url])=>url.endsWith("/reading/accept"))).toHaveLength(1);
  }finally{fetch.mockRestore();}
});

it("follows a shared pool from either spender and keeps split evidence and recovery clauses distinct",async()=>{
  const {ReadingView}=await import("./Reading");
  const names=["Spark pool","Drift","Brace","Mend","Mend (see Techniques)","Brace","Brace notes"];
  const texts=["Spark pool · four d8s.","Drift spends one spark.","Brace spends","Mend · 3 uses.",
    "Recover all at dawn. Unless…","Brace · iron fitting."," one spark.","Only if…"];
  const link=(id:string,from:string,to:string,kind:string,amount:string,trigger?:string)=>({
    id,from,to,kind,facts:[{key:"amount",printed:"",state:"known",value:amount},
      ...(trigger?[{key:"trigger",printed:"",state:"known",value:trigger}]:[])]
  });
  render(<ReadingView exceptions={[]} reading={{
    evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:2,sha256:"test"},
      spans:texts.map((text,i)=>({id:String(i),page:i===4?2:1,text,locator:{field:"Column "+i}}))},
    interpretation:{version:"v",review:"accepted",entries:names.map((label,i)=>({
      id:String(i),label,roles:["capability"],facts:[],refs:i===2?[["2",0,12],["6",0,11]]:i===6?[["7",0,8]]:[[String(i),0,texts[i].length]]
    })),links:[link("alt","2","6","alternate-description",""),link("d","1","0","spends","1"),link("b","2","0","spends","1"),
      link("m","3","4","alternate-description",""),link("r","3","3","restores","1","dusk"),
      link("f","4","3","restores","all","dawn")],
      unresolved:[{reason:"Missing condition",refs:[["7",0,8]],candidates:["6"]},{reason:"Incomplete text",refs:[["4",0,texts[4].length]],candidates:["4"]}]},
    view:{groups:[{id:"g",layout:"rows",label:"Techniques",entries:["0","1","2","3"]},
      {id:"h",layout:"rows",label:"Gifts",entries:["4"]},{id:"i",layout:"rows",label:"Equipment",entries:["5"]}]}
  }}/>);
  fireEvent.click(screen.getByText("Drift"));
  const drift=within(screen.getByText("Drift").closest("details")!);
  fireEvent.click(drift.getByText("Drift spends Spark pool"));
  fireEvent.click(await drift.findByText("Brace spends Spark pool"));
  expect(await drift.findByText("Brace spends")).toBeVisible();
  expect(drift.getByText("one spark.")).toBeVisible();
  expect(drift.getByText("Only if…")).toBeVisible();
  expect(drift.getByText("Missing condition")).toBeVisible();
  expect(drift.queryByText(/iron fitting/)).toBeNull();
  fireEvent.click(screen.getByText("Mend (see Techniques)"));
  expect(screen.getAllByText("Incomplete text").some(el=>el.closest("details")?.open)).toBe(true);
  expect(screen.getAllByText("Mend restores Mend")).toHaveLength(2);
  expect(screen.getAllByText("Mend (see Techniques) restores Mend")).toHaveLength(2);
});

it("resumes only unprepared revisions after a pause and never publishes a draft silently",async()=>{
  const {ReadingQueue}=await import("./ReadingQueue");
  const api=await import("./api");
  const proto=HTMLDialogElement.prototype;
  Object.assign(proto,{showModal:vi.fn(),close:vi.fn()});
  const list=records.map((s,i)=>({...s,name:"Scout",level:"4",base:i===0?"accepted":null,
    version:i===0?"version":null,exceptions:null,unresolved:null}));
  vi.mocked(api.readingInventory).mockResolvedValueOnce(list)
    .mockResolvedValueOnce(list.map((r,i)=>i===1?{...r,base:"staged",exceptions:0,unresolved:0}:r));
  const draft={base:"staged",exceptions:[],reading:{
    evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:2,sha256:"test"},spans:[]},
    interpretation:{review:"draft",entries:[],version:"draft",links:[],unresolved:[]},view:{groups:[]},
  }};
  const read=vi.mocked(api.readCharacter).mockClear().mockResolvedValueOnce(draft)
    .mockImplementationOnce(()=>new Promise<null>(()=>{})).mockResolvedValueOnce(draft);
  const accept=vi.mocked(api.acceptReading).mockClear();
  const page=render(<ReadingQueue world="test" catalog={data} close={vi.fn()}/>);
  try{
    fireEvent.click(await screen.findByText("Prepare 2 remaining"));
    await screen.findByText(/Preparing 2 of 2/);
    fireEvent.click(screen.getByText("Pause"));
    expect(read.mock.calls[1][4]?.aborted).toBe(true);
    fireEvent.click(screen.getByText("Refresh progress"));
    fireEvent.click(await screen.findByText("Prepare 1 remaining"));
    await screen.findByText(/2 to review · 0 unprepared/);
    expect(read.mock.calls.map(call=>call[2].revision)).toEqual([2,1,1]);
    expect(accept).not.toHaveBeenCalled();
  }finally{
    page.unmount();
    Reflect.deleteProperty(proto,"showModal");Reflect.deleteProperty(proto,"close");
  }
});

it("skips an unreadable PDF but stops on an authorization failure",async()=>{
  const {ReadingQueue}=await import("./ReadingQueue");
  const api=await import("./api");
  const proto=HTMLDialogElement.prototype;
  Object.assign(proto,{showModal:vi.fn(),close:vi.fn()});
  const list=records.map(s=>({...s,name:"Scout",level:"4",base:null,version:null,exceptions:null,unresolved:null}));
  vi.mocked(api.readingInventory).mockResolvedValueOnce(list);
  const read=vi.mocked(api.readCharacter).mockClear().mockRejectedValueOnce(new api.InvalidSheet("bad PDF"))
    .mockResolvedValueOnce({base:"ok",exceptions:[],reading:{
      evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:2,sha256:"test"},spans:[]},
      interpretation:{review:"draft",entries:[],version:"draft",links:[],unresolved:[]},view:{groups:[]},
    }}).mockRejectedValueOnce(Error("Access revoked"));
  const page=render(<ReadingQueue world="test" catalog={data} close={vi.fn()}/>);
  try{
    fireEvent.click(await screen.findByText("Prepare 3 remaining"));
    expect(await screen.findByRole("alert",{hidden:true})).toHaveTextContent("Access revoked");
    expect(screen.getByText(/Check PDF/)).toBeTruthy();
    expect(screen.getByText(/1 to review · 2 unprepared/)).toBeTruthy();
    expect(read).toHaveBeenCalledTimes(3);
  }finally{
    page.unmount();
    Reflect.deleteProperty(proto,"showModal");Reflect.deleteProperty(proto,"close");
  }
});

it("keeps a delayed queue acceptance on its own revision and refreshes the roster on close",async()=>{
  const {ReadingQueue}=await import("./ReadingQueue");
  const api=await import("./api");
  const proto=HTMLDialogElement.prototype;
  Object.assign(proto,{showModal:vi.fn(),close:vi.fn()});
  const row={...records[0],name:"Scout",level:"5",base:"a",version:null,exceptions:0,unresolved:0};
  vi.mocked(api.readingInventory).mockResolvedValueOnce([row]).mockResolvedValueOnce([{...row,version:"accepted"}]);
  vi.mocked(api.readCharacter).mockResolvedValueOnce({base:"a",exceptions:[],reading:{
    evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:3,sha256:records[0].digest},
      spans:[{id:"a",page:2,text:"Glow",locator:{field:"Lamps"}}]},
    interpretation:{version:"v",review:"draft",links:[],unresolved:[],entries:[
      {id:"x",label:"Glow",roles:["passage"],facts:[],refs:[["a",0,4]]}]},
    view:{groups:[]}
  }});
  let complete!:()=>void;
  vi.mocked(api.acceptReading).mockImplementationOnce(()=>new Promise<void>(resolve=>{complete=resolve;}));
  const close=vi.fn();
  const page=render(<ReadingQueue world="test" catalog={data} close={close}/>);
  try{
    fireEvent.click(await screen.findByText("Review"));
    fireEvent.click(await screen.findByText("Accept reading"));
    expect(screen.getByText(/All revisions/)).toBeDisabled();
    expect(screen.getByLabelText("Close review")).toBeDisabled();
    fireEvent(page.container.querySelector("dialog")!,new Event("cancel",{cancelable:true}));
    expect(close).not.toHaveBeenCalled();
    complete();
    await screen.findByText(/1 accepted/);
    fireEvent.click(screen.getByLabelText("Close review"));
    expect(close).toHaveBeenCalledWith(true);
  }finally{
    page.unmount();
    Reflect.deleteProperty(proto,"showModal");Reflect.deleteProperty(proto,"close");
  }
});

import {compareReadings} from "./Progression";
import type {Reading} from "./Reading";

function comparison(cost:number,group:string):Reading{
  const labels=["Beacon","Beacon","Signal Flint",cost===2?"Flash":"Spark"];
  return {
    evidence:{source:{managed_world:"test",native_world:"space",pc:"one",revision:3-cost,sha256:"test"},
      spans:labels.map((label,i)=>({id:String(i),page:1,locator:{field:i===1?"Equipment":"Actions"},
        text:[label+" fires","lantern","Restore one at sunset",label][i]}))},
    interpretation:{version:"v",review:"accepted",unresolved:[],
      entries:labels.map((label,i)=>({label,id:String(i),refs:[String(i)],roles:["passage"],facts:[]})),
      links:[{id:"link",from:"0",to:"2",kind:"spends",facts:[{key:"amount",state:"known",printed:"",value:cost}]}]},
    view:{groups:[{id:"g",label:group,entries:["1"],layout:"rows"}]},
  };
}

it("compares reviewed costs separately from printed and grouping changes",()=>{
  const a=comparison(2,"Gear"),b=comparison(1,"Equipment");
  const diff=compareReadings(a,b);
  expect(diff.map(d=>d.kind)).toEqual(["Interpretation changed","Grouping only","Removed from reading","Added to reading"]);
  expect(diff[0].before?.terms[0]).toContain("amount 2");
  expect(diff[0].after?.terms[0]).toContain("amount 1");
  b.evidence.spans[0].text="Beacon fires twice";
  expect(compareReadings(a,b)[0].kind).toBe("Source changed");
});

it("abstains on repeated identities within one field and on moved entries",()=>{
  const a=comparison(2,"Gear"),b=comparison(2,"Gear");
  b.evidence.spans[1].locator.field="Actions";
  b.evidence.spans[2].locator.field="Pools";
  expect(compareReadings(a,b).map(d=>d.kind)).toEqual(Array(6).fill("Uncertain match"));
});

it("shows unchanged recovery beside changed costs and disambiguates linked passages",async()=>{
  const {Progression}=await import("./Progression");
  const api=await import("./api");
  const a=comparison(2,"Gear"),b=comparison(1,"Gear");
  for(const reading of [a,b])vi.mocked(api.readCharacter).mockResolvedValueOnce({base:"ok",reading,exceptions:[]});
  render(<Progression world="test" catalog={data} before={records[1]} after={records[0]}/>);
  fireEvent.click(await screen.findByText("Beacon"));
  expect(screen.getByText("Linked source text unchanged")).toBeVisible();
  expect(screen.getAllByText(/Restore one at sunset/)[0]).toBeVisible();
  const c=comparison(2,"Gear");
  c.interpretation.entries[3].label="Signal Flint";
  a.interpretation.entries[3].label="Signal Flint";
  c.interpretation.links[0].to="3";
  expect(compareReadings(a,c)[0].kind).toBe("Interpretation changed");
});

it("retains zero when a previously blank metric gains a value",()=>{
  const a=comparison(2,"Gear"),b=comparison(2,"Gear");
  a.evidence.spans[3].text="";
  b.evidence.spans[3].text="0";
  expect(compareReadings(a,b)).toMatchObject([{kind:"Source changed",before:{text:""},after:{text:"0"}}]);
});

it("keeps swapped costs paired with same-name pool passages",()=>{
  const a=comparison(2,"Gear"),b=comparison(2,"Gear");
  for(const item of [a,b]){
    item.interpretation.entries[3].label="Signal Flint";
    const link=item.interpretation.links[0];
    item.interpretation.links.push({...link,id:"second",to:"3",facts:[{...link.facts[0],value:1}]});
  }
  b.interpretation.links[0].facts[0].value=1;
  b.interpretation.links[1].facts[0].value=2;
  expect(compareReadings(a,b)[0]).toMatchObject({kind:"Interpretation changed",before:{name:"Beacon"}});
});

import {CombatReference} from "./CombatReference";

it("opens the pinned combat revision on demand and refuses mismatched sources",async()=>{
  const api=await import("./api");
  const read=vi.mocked(api.readCharacter);
  const pin={native_world_id:"space",pc_id:"one",operation_id:"op1",revision:2,initiative_bonus:0};
  vi.mocked(roster).mockResolvedValue({...data,sheets:records});
  const reading=comparison(2,"Signals");
  reading.view.groups[0].entries=["0","2"];
  reading.interpretation.links.push({id:"r",from:"0",to:"2",kind:"requires",facts:[]});
  read.mockClear().mockResolvedValueOnce({reading,base:"v",exceptions:[]});
  const view=render(<CombatReference world="test" pin={pin}/>);
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText(/Show sheet reference/));
  expect(await screen.findByText(/Remaining uses are unknown/)).toBeVisible();
  expect(read).toHaveBeenCalledWith("test",expect.anything(),records[1],false,expect.anything());
  fireEvent.click(screen.getByText("Beacon"));
  const ability=within(screen.getByText("Beacon").closest("details")!);
  fireEvent.click(await ability.findByText("Beacon spends Signal Flint"));
  expect(await ability.findByText("amount · 2")).toBeVisible();
  expect(ability.getByText("Beacon requires Signal Flint")).toBeVisible();
  expect(ability.getByText("Restore one at sunset")).toBeVisible();
  for(const wrong of [{native_world_id:"another"},{operation_id:"op2"},{revision:1},{pc_id:"other"}]){
    view.rerender(<CombatReference world="test" pin={{...pin,...wrong}}/>);
    await screen.findByText(/Pinned sheet unavailable/);
    expect(screen.queryByText(/Remaining uses are unknown/)).toBeNull();
  }
  expect(read).toHaveBeenCalledTimes(1);
});

import {Availability} from "./Availability";

it("answers only from the reauthorized revision and never reports capacity as remaining",async()=>{
  const api=await import("./api");
  const reading=comparison(2,"Gear");
  reading.interpretation.entries[2].facts=[{state:"known",key:"printed_usage",printed:"4 per trip"}];
  const read=vi.mocked(api.readCharacter).mockClear()
    .mockResolvedValueOnce({base:"v",reading,exceptions:[]})
    .mockRejectedValueOnce(Error("private"))
    .mockResolvedValueOnce({base:"v",reading,exceptions:[]});
  render(<Availability world="test" record={records[2]} catalog={data} reading={reading}/>);
  fireEvent.click(screen.getByText("Ask Buddy about availability"));
  const entry=await screen.findByLabelText("Sheet entry");
  fireEvent.change(entry,{target:{value:"0"}});
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Can I use this now?"));
  expect(await screen.findByText("Beacon · Revision 1")).toBeVisible();
  expect(screen.getByText("Printed limit · 4 per trip")).toBeVisible();
  expect(screen.getByText(/Remaining uses and current conditions are unknown/)).toBeVisible();
  expect(screen.getByText(/amount 2/)).toBeVisible();
  expect(screen.getByText("p. 1 · Actions · 2")).toBeVisible();
  fireEvent.change(entry,{target:{value:"1"}});
  fireEvent.click(screen.getByText("Can I use this now?"));
  await screen.findByText(/Unable to verify access/);
  expect(screen.queryByText(/Printed limit/)).toBeNull();
  fireEvent.click(screen.getByText("Dismiss answer"));
  fireEvent.click(screen.getByText("Can I use this now?"));
  expect(await screen.findByText("No reviewed usage terms found.")).toBeVisible();
});

it("answers from the linked Actions passage when asked via Features",async()=>{
  const api=await import("./api");
  const reading=comparison(2,"Gear");
  reading.interpretation.entries[3].label="Beacon (see Actions)";
  reading.interpretation.links.push({id:"alt",kind:"alternate-description",from:"0",to:"3",facts:[]});
  vi.mocked(api.readCharacter).mockResolvedValueOnce({base:"v",reading,exceptions:[]});
  render(<Availability world="test" record={records[2]} catalog={data} reading={reading}/>);
  fireEvent.click(screen.getByText("Ask Buddy about availability"));
  fireEvent.change(await screen.findByLabelText("Sheet entry"),{target:{value:"3"}});
  fireEvent.click(screen.getByText("Can I use this now?"));
  expect(await screen.findByText(/amount 2/)).toBeVisible();
  expect(screen.getByText("p. 1 · Actions · 0")).toBeVisible();
  expect(screen.getByText("p. 1 · Actions · 3")).toBeVisible();
});

it("renders a level-free revision without fabricated scores or a null level",async()=>{
  const sheet={...records[2].sheet,level:null,name:"Pilot",inventory:"Chart"};
  vi.mocked(roster).mockResolvedValueOnce({...data,sheets:[{...records[2],sheet}]});
  render(<Players world="test" name="Demo"/>);
  await screen.findByRole("heading",{name:"Pilot"});
  expect(screen.getByText("Sheet history")).toBeVisible();
  expect(screen.queryByText("Ability scores")).toBeNull();
  expect(screen.queryByText(/Level null/)).toBeNull();
  fireEvent.click(screen.getByText("Saved fields"));
  expect(screen.getByText(/Chart/)).toBeVisible();
});

it("requires a conscious choice to save without a level and keeps the sheet identity",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.spyOn(api,"original").mockResolvedValue(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const upload=vi.spyOn(api,"sheetUpload");
  const write=vi.spyOn(api,"save").mockResolvedValueOnce(records[0]);
  const done=vi.fn();
  render(<SheetReview mode="correct" world="test" catalog={data} prior={records[0]} close={vi.fn()} done={done}/>);
  fireEvent.change(await screen.findByLabelText("Level *"),{target:{value:""}});
  expect(screen.getByText("Save new version")).toBeDisabled();
  fireEvent.click(screen.getByLabelText("This sheet has no level"));
  expect(screen.queryByLabelText("Level *")).toBeNull();
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(done).toHaveBeenCalled());
  expect(upload).toHaveBeenCalledWith(expect.objectContaining({level_free:true,pc_id:"one",expected:3,
    sheet:expect.objectContaining({name:"Scout",level:null})}),expect.any(File));
  upload.mockRestore();
  write.mockRestore();
});

it("does not carry a no-level decision to a new PDF",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  const prior={...records[2],sheet:{...records[2].sheet,level:null}};
  const pdf=Object.assign(new File(["%PDF-test"],"new.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)});
  const parser=vi.spyOn(await import("./importSheet"),"readWidgets").mockResolvedValueOnce(records[1].sheet);
  const upload=vi.spyOn(api,"sheetUpload");
  const write=vi.spyOn(api,"save").mockResolvedValueOnce(records[1]);
  const done=vi.fn();
  render(<SheetReview mode="update" world="test" catalog={data} prior={prior} close={vi.fn()} done={done}/>);
  fireEvent.change(screen.getByLabelText("Character sheet PDF"),{target:{files:[pdf]}});
  expect(await screen.findByLabelText("This sheet has no level")).not.toBeChecked();
  expect(screen.getByLabelText("Level *")).toHaveValue(5);
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(done).toHaveBeenCalled());
  const metadata=upload.mock.calls[0][0];
  expect(metadata).toMatchObject({sheet:{level:5},expected:1});
  expect(metadata).not.toHaveProperty("level_free");
  parser.mockRestore();upload.mockRestore();write.mockRestore();
});

it("uses passage headings for repeated PDF fields and spaces fallback labels",async()=>{
  const {ReadingView}=await import("./Reading");
  const fields=["SaveModifiers","ProficienciesLang","ProficienciesLang","ProficienciesLang","VitalFields"];
  const headings=["SaveModifiers","WEAPONS","TOOLS","LANGUAGES","HP"];
  const values=["Save bonus","Bow","Compass","Elvish","30"];
  render(<ReadingView exceptions={[]} reading={{
    evidence:{spans:fields.map((field,i)=>({id:String(i),page:1,text:values[i],locator:{field}}))},
    interpretation:{links:[],unresolved:[],entries:fields.map((label,i)=>({
      id:String(i),label,roles:["passage"],facts:[],refs:[String(i)]
    }))},
    view:{groups:headings.map((label,i)=>({id:String(i),label,layout:"rows",entries:[String(i)]}))}
  }}/>);
  fireEvent.click(screen.getByText(/Other fields/));
  await screen.findByText("Save Modifiers");
  expect(screen.queryByText("ProficienciesLang")).toBeNull();
  ["Save Modifiers","Weapons","Tools","Languages","HP"].forEach((label,i)=>{
    fireEvent.click(screen.getByText(label));
    expect(screen.getByText(values[i])).toBeVisible();
  });
});

it("automatically previews only missing revisions and never accepts on open",async()=>{
  const {CharacterReader}=await import("./CharacterReader");
  const api=await import("./api");
  const reading=comparison(2,"Signals");
  reading.interpretation.review="draft";
  const read=vi.mocked(api.readCharacter).mockClear().mockResolvedValueOnce(null)
    .mockResolvedValueOnce({base:"draft",reading,exceptions:[]});
  const accept=vi.mocked(api.acceptReading).mockClear();
  render(<StrictMode><CharacterReader world="test" catalog={data} record={records[1]}/></StrictMode>);
  await screen.findByText("Beacon");
  expect(read.mock.calls.map(c=>c[3])).toEqual([false,true]);
  expect(accept).not.toHaveBeenCalled();
  expect(screen.queryByText(/Preview actions|Read action fields/)).toBeNull();
});

it.each(["invalid","unavailable"])("uses verified PDF fields when preview is %s",async kind=>{
  const {CharacterReader}=await import("./CharacterReader");
  const api=await import("./api");
  const saved={base:"saved",reading:comparison(2,"Signals"),exceptions:[]};
  saved.reading.interpretation.entries[1].refs=[["1",0,7]];
  const read=vi.mocked(api.readCharacter);
  if(kind==="invalid")read.mockResolvedValueOnce(null).mockRejectedValueOnce(new api.InvalidSheet("Unreadable"));
  else read.mockResolvedValueOnce(saved).mockRejectedValueOnce(new api.PreviewUnavailable("offline")).mockResolvedValueOnce(saved);
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File([],"pc.pdf"),{arrayBuffer:async()=>new ArrayBuffer(0)}));
  const pdf=await import("pdfjs-dist");
  const task={promise:Promise.resolve({numPages:1,getPage:async()=>({getAnnotations:async()=>[{fieldName:"Actions1",fieldValue:"Parry"}]})}),destroy:async()=>{}};
  const spy=vi.spyOn(pdf,"getDocument").mockReturnValue(task as unknown as ReturnType<typeof pdf.getDocument>);
  try{
    render(<CharacterReader world="test" catalog={data} record={records[1]}/>);
    if(kind==="unavailable")fireEvent.click(await screen.findByText("Reinterpret saved source"));
    await screen.findByText("Parry");
    if(kind==="unavailable"){
      fireEvent.click(screen.getByText("Back to saved reading"));
      await screen.findByText("Beacon");
      expect(screen.queryByText("Parry")).toBeNull();
    }
  }finally{spy.mockRestore();}
});

it("does not download a PDF when preview detects a changed source",async()=>{
  const {CharacterReader}=await import("./CharacterReader");
  const api=await import("./api");
  vi.mocked(api.readCharacter).mockResolvedValueOnce(null).mockRejectedValueOnce(Error("Source changed"));
  const original=vi.mocked(api.original).mockClear();
  render(<CharacterReader world="test" catalog={data} record={records[1]}/>);
  await screen.findByText("Source changed");
  expect(original).not.toHaveBeenCalled();
});

it("rejects fallback bytes from a different revision before parsing",async()=>{
  const {SheetActions}=await import("./SheetActions");
  const api=await import("./api");
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File([],"wrong.pdf"),{arrayBuffer:async()=>new ArrayBuffer(1)}));
  const spy=vi.spyOn(await import("pdfjs-dist"),"getDocument");
  try{
    render(<SheetActions world="test" record={records[0]}/>);
    await screen.findByText("Retry actions");
    expect(spy).not.toHaveBeenCalled();
  }finally{spy.mockRestore();}
});

it('waits for the reading before offering a manual fallback spell',async()=>{
  const {CharacterReader}=await import('./CharacterReader');
  const service=await import('./api');
  let release!:(value:null)=>void;
  const pending=new Promise<null>(resolve=>{release=resolve;});
  const mock=vi.spyOn(service,'readCharacter').mockReturnValue(pending);
  try{
    const record={...records[0],sheet:{...records[0].sheet,spellcasting:'Quiet Mist'}};
    render(<CharacterReader world="test" catalog={data} record={record}/>);
    expect(screen.queryByRole('button',{name:'Quiet Mist'})).toBeNull();
    release(null);
    expect(await screen.findByRole('button',{name:'Quiet Mist'})).toBeTruthy();
  }finally{mock.mockRestore();}
});

it("folds the shared character sections independently and keeps Inventory ahead of long spells",async()=>{
  const {CharacterSheet}=await import("./SheetView");
  const record={...records[0],sheet:{...records[0].sheet,attacks:"Shortbow",spellcasting:"Fire Bolt"}};
  render(<CharacterSheet world="test" record={record} catalog={data}/>);
  const spell=await screen.findByText("Fire Bolt");
  const inventory=screen.getByText("Inventory");
  expect(inventory.compareDocumentPosition(spell)&Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  for(const name of ["Ability scores","Attacks","Spells","Actions & features"]){
    const summary=screen.getByText(name,{selector:"summary"});
    expect(summary.parentElement).toHaveAttribute("open");
    fireEvent.click(summary);
    expect(summary.parentElement).not.toHaveAttribute("open");
  }
  expect(screen.getByText("Shortbow")).not.toBeVisible();
  expect(spell).not.toBeVisible();
  fireEvent.click(screen.getByText("Spells",{selector:"summary"}));
  expect(spell).toBeVisible();
  expect(screen.getByText("Shortbow")).not.toBeVisible();
  expect(inventory).toBeVisible();
});

it("respects folding actions before the saved reading arrives",async()=>{
  const {CharacterSheet}=await import("./SheetView");
  const service=await import("./api");
  const saved={base:"auto",reading:comparison(2,"Signals"),exceptions:[]};
  let finish!:(result:typeof saved)=>void;
  const read=vi.spyOn(service,"readCharacter").mockReturnValueOnce(new Promise(resolve=>{finish=resolve;}));
  render(<CharacterSheet world="test" record={records[0]} catalog={data} combatSpells={()=>null}/>);
  await waitFor(()=>expect(read).toHaveBeenCalled());
  fireEvent.click(screen.getByText("Actions & features"));
  finish(saved);
  await waitFor(()=>expect(screen.queryByText("Loading actions…")).toBeNull());
  expect(screen.getByText("Actions & features").parentElement).not.toHaveAttribute("open");
  read.mockRestore();
});

it("keeps inventory recovery and sheet commands together above the paper",async()=>{
  const api=await import("./api");
  vi.mocked(roster).mockResolvedValueOnce(data);
  const inventory=vi.spyOn(api,"api").mockClear().mockRejectedValueOnce(Error("Offline"))
    .mockResolvedValueOnce(Response.json({campaign:"a",campaigns:["a"],can_review:true,items:[]}));
  render(<Players world="test" name="Demo"/>);
  const nav=within(await screen.findByRole("navigation",{name:"Character sheet"}));
  expect(nav.getByText("Edit sheet")).toBeVisible();
  expect(nav.getByText("Add to combat")).toBeVisible();
  expect(inventory).toHaveBeenCalledTimes(1);
  fireEvent.click(nav.getByText("↓ Inventory"));
  expect(await screen.findByText("Offline")).toBeVisible();
  expect(screen.getByText("Inventory")).toHaveFocus();
  expect(screen.queryByText("Load World")).toBeNull();
  fireEvent.click(nav.getByRole("button",{name:"Retry inventory"}));
  const filters=await nav.findByText("Filters");
  expect(screen.queryByLabelText("Campaign")).toBeNull();
  fireEvent.click(filters);
  fireEvent.keyDown(nav.getByLabelText("Through session"),{key:"Escape"});
  expect(filters).toHaveFocus();
  expect(screen.queryByLabelText("Through session")).toBeNull();
  fireEvent.click(nav.getByText("+ Item"));
  expect(screen.getByLabelText("Item name")).toBeVisible();
  expect(nav.getByRole("button",{name:"Refresh inventory"})).toBeDisabled();
  fireEvent.click(screen.getByText("Inventory"));
  await waitFor(()=>expect(nav.queryByText("+ Item")).toBeNull());
  expect(inventory).toHaveBeenCalledTimes(2);
  inventory.mockRestore();
});

it("recovers the same saved Combat reading without staging a preview",async()=>{
  const {CharacterReader}=await import("./CharacterReader");
  const read=vi.spyOn(await import("./api"),"readCharacter")
    .mockRejectedValueOnce(new TypeError("Failed to fetch")).mockResolvedValueOnce(null);
  render(<CharacterReader world="test" catalog={data} record={records[0]} combatSpells={()=>null}/>);
  expect(await screen.findByText(/Review this revision in Players/)).toBeVisible();
  expect(read).toHaveBeenCalledTimes(2);
  expect(read.mock.calls[1]).toEqual(read.mock.calls[0]);
  expect(read.mock.calls[1][3]).toBe(false);
  read.mockRestore();
});

it("reconnects the saved Players read but never replays a preview",async()=>{
  const {CharacterReader}=await import("./CharacterReader");
  const read=vi.spyOn(await import("./api"),"readCharacter").mockClear()
    .mockRejectedValueOnce(new TypeError("Failed to fetch")).mockResolvedValueOnce(null)
    .mockRejectedValueOnce(new TypeError("Preview interrupted"));
  try{
    render(<CharacterReader world="test" catalog={data} record={records[0]}/>);
    expect(await screen.findByText("Preview interrupted")).toBeVisible();
    expect(read.mock.calls.map(call=>call[3])).toEqual([false,false,true]);
  }finally{read.mockRestore();}
});

it.each([false,true])("keeps the printed and derived proficiency on the exact sheet (combat=%s)",combat=>{
  const show=(proficiency:number|null,bonus?:number,total=6)=>{
    const record={...records[1],sheet:{...records[1].sheet,classes:"Bard 4 / Fighter 2",level:6,proficiency},
      progression:bonus===undefined?undefined:{bonus,total}};
    const current={...records[0],sheet:{...record.sheet,classes:"Other 6",proficiency:4}};
    return <CharacterSheet pending world="test" catalog={{...data,sheets:[current]}} record={record}
      combatSpells={combat?()=>null:undefined}/>;
  };
  const view=render(show(2,3));
  const line=()=>screen.getByText("Proficiency bonus");
  expect(line()).toHaveTextContent("Sheet +2 · SRD +3");
  view.rerender(show(null,3));
  expect(line()).toHaveTextContent("Proficiency bonus SRD +3");
  view.rerender(show(3,3));
  expect(line()).toHaveTextContent(/^Proficiency bonus \+3$/);
  expect(screen.getByTitle("SRD 5.2.1 · Level 6")).toHaveTextContent("+3");
  view.rerender(show(2,3,5));
  expect(line()).toHaveTextContent(/^Proficiency bonus \+2$/);
  view.rerender(show(null));
  expect(line()).toHaveTextContent("Proficiency bonus —");
});

it.each([false,true])("keeps the multiclass score check with the selected revision (combat=%s)",combat=>{
  const record={...records[1],sheet:{...records[1].sheet,level:4,classes:"Fighter 4"},
    progression:{total:4,bonus:2,entry:{minimum:13,checks:{
      fighter:{mode:"any" as const,fields:["strength","dexterity"],met:true},
      monk:{mode:"all" as const,fields:["dexterity","wisdom"],met:null},
      barbarian:{mode:"all" as const,fields:["strength"],met:false},
      rogue:{mode:"all" as const,fields:["dexterity"],met:true}},
      candidates:{monk:null,barbarian:false,rogue:true}}}};
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  const summary=screen.getByText("Multiclass requirements");
  expect(summary.parentElement).not.toHaveAttribute("open");
  fireEvent.click(summary);
  expect(screen.getByText("New classes meeting the score check").parentElement)
    .toHaveTextContent(/· Rogue$/);
  for(const text of ["Fighter (current)","STR or DEX · Met","DEX and WIS · Missing score","STR · Too low"])
    expect(screen.getByText(text)).toBeVisible();
  view.rerender(<CharacterSheet pending record={records[0]} {...props}/>);
  expect(screen.queryByText("Multiclass requirements")).toBeNull();
});

it.each([false,true])("separates slot capacity from remaining uses (combat=%s)",combat=>{
  const show=(shared:SlotCapacity["shared"],total=9)=>{
    const record={...records[0],sheet:{...records[0].sheet,level:9},
      progression:{total,bonus:4,capacity:{shared,independent:{warlock:[1,2] as [number,number]}}}};
    return <Spells raw="" combat={combat} record={record} balance={combat?<small>1/2 slots</small>:null}/>;
  };
  const view=render(show({owners:["ranger","sorcerer"],rank:5,counts:[4,3,2,null]}));
  expect(screen.getByText("SRD slot capacity").parentElement).toHaveTextContent(/L1 × 4 · L2 × 3 · L3 × 2$/);
  expect(screen.getByText("SRD Warlock slot capacity").parentElement).toHaveTextContent("L1 × 2");
  expect(!!screen.queryByText("1/2 slots")).toBe(combat);
  view.rerender(show({owners:["paladin","ranger"],held:true}));
  expect(screen.getByText(/Shared slots need a rounding ruling/)).toBeVisible();
  expect(screen.getByText("SRD Warlock slot capacity")).toBeVisible();
  view.rerender(show(null,4));
  expect(screen.queryByText("SRD Warlock slot capacity")).toBeNull();
});

it.each([false,true])("keeps checked source lists distinct from spell offers (combat=%s)",combat=>{
  const action=vi.fn();
  const record={...records[0],sheet:{...records[0].sheet,level:3,
    spell_rosters:{wizard:{program:"a".repeat(64),rank:1,cantrips:[],prepared:["spell_sleep"],collection:["spell_sleep"]}}}};
  const view=render(<Spells record={{...record,progression:{total:3,bonus:2,
    spell_rosters:{wizard:{cantrips:["Light"],prepared:["Sleep"]}}}}}
    raw="Other spell" combat={combat} action={action}/>);
  fireEvent.click(screen.getByText("Wizard · 1 prepared"));
  expect(screen.getByRole("button",{name:"Sleep"})).toBeVisible();
  expect(screen.getByRole("button",{name:"Light"})).toBeVisible();
  expect(screen.getByRole("button",{name:"Other spell"})).toBeVisible();
  expect(action).not.toHaveBeenCalled();
  view.rerender(<Spells record={record} raw="" combat={combat} action={action}/>);
  expect(screen.getByText(/Spell list comparison unavailable/)).toBeVisible();
  expect(screen.queryByText("Sleep")).toBeNull();
});

it.each([false,true])("inspects class options separately from recorded spells (combat=%s)",async combat=>{
  const action=vi.fn();
  const show=(total:number)=><Spells raw="" combat={combat} action={action} record={{
    ...records[0],sheet:{...records[0].sheet,level:3},
    progression:{total,bonus:2,capacity:{shared:{owners:["wizard","bard"],rank:3,counts:[4,2]},independent:{}},
      selection:{
        wizard:{casting:{axis:"intelligence",values:{attack:5,difficulty:13}},cantrips:3,prepared:4,ceiling:1,change:{event:"refresh",limit:"all"},cantrip_change:{event:"refresh",limit:"one"},options:[
          {state:"collection",tier:1,names:["Sleep"]},{state:"higher",tier:2,names:["Darkness"]},
          {state:"conflicting_classification",tier:null,names:["Flaming Sphere"]}]},
        bard:{casting:{axis:"charisma",values:null},cantrips:2,prepared:5,ceiling:1,change:{event:"advance",limit:"one"},options:[{state:"ordinary",tier:1,names:["Bane"]}]}
      }}
  }}/>;
  const view=render(show(3));
  expect(view.container.querySelector("[data-recorded]")).toBeNull();
  fireEvent.click(screen.getByText(/Bard choices/));
  expect(screen.getByText("When you gain a Bard level, you can replace up to one prepared spell.")).toBeVisible();
  fireEvent.click(screen.getByText("Wizard choices · through level 1"));
  expect(screen.getByText("Base · INT · Attack +5 · Save DC 13")).toBeVisible();
  expect(screen.getByText("Base attack and save DC need charisma.")).toBeVisible();
  expect(screen.getByText(/3 cantrips · 4 prepared/)).toBeVisible();
  expect(screen.getByText("After a Long Rest, you can replace any number of prepared spells and up to one cantrip.")).toBeVisible();
  expect(screen.getByText(/Sources disagree/)).toBeVisible();
  expect(screen.queryByText(/Level 2/)).toBeNull();
  expect(screen.queryByText("Sleep")).toBeNull();
  fireEvent.click(screen.getByText("Level 1 · 1 · Spellbook required"));
  fireEvent.click(await screen.findByRole("button",{name:"Sleep"}));
  expect(await screen.findByText(/^SRD 5\.2\.1 · p\. \d+$/,{selector:"div"})).toBeInTheDocument();
  expect(action).not.toHaveBeenCalled();
  expect(screen.queryByRole("button",{name:/Cast/})).toBeNull();
  view.rerender(show(2));
  expect(screen.queryByText(/Wizard choices/)).toBeNull();
  expect(screen.queryByText(/Save DC 13/)).toBeNull();
});

it.each([false,true])("shows only class milestones for this revision (combat=%s)",combat=>{
  const record={...records[1],sheet:{...records[1].sheet,level:4,classes:"Pilot 3 / Scout 1"},
    progression:{total:4,bonus:2,milestones:{
      pilot:{level:3,pending:true,limits:{tank:{column:"Fuel",capacity:3}},entries:[
        {level:1,title:"Beacon",repeat:false},{level:1,title:"Radar",repeat:false},
        {level:3,title:"Beacon",repeat:true}]},
      scout:{level:1,pending:false,limits:{stock:{column:"Fuel",capacity:1}},entries:[{level:1,title:"Ambush",repeat:false}]}}}};
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  const summary=screen.getByText("Class progression");
  expect(summary.parentElement).not.toHaveAttribute("open");
  fireEvent.click(summary);
  expect(screen.getByText("Pilot 3").parentElement).toHaveTextContent("Fuel · Max 3");
  expect(screen.getByText("Scout 1").parentElement).toHaveTextContent("Fuel · Max 1");
  expect(screen.getByText("Pilot 3").parentElement).toHaveTextContent("Level 1 · Beacon · Radar");
  expect(screen.getByText("Pilot 3").parentElement).toHaveTextContent("Level 3 · Beacon (again)");
  expect(screen.getByText("Scout 1").parentElement).toHaveTextContent("Level 1 · Ambush");
  expect(screen.getAllByText(/Subclass choice unavailable/)).toHaveLength(1);
  view.rerender(<CharacterSheet pending record={{...record,progression:{...record.progression,total:3}}} {...props}/>);
  expect(screen.queryByText("Class progression")).toBeNull();
});

it.each([false,true])("separates earned dice from estimates and balances (combat=%s)",combat=>{
  const record={...records[1],sheet:{...records[1].sheet,level:4}};
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const progression={total:4,bonus:2,growth:{base:27,pools:{"8":4}}};
  const view=render(<CharacterSheet pending record={{...record,progression}} {...props}/>);
  const summary=screen.getByText("Class progression");
  expect(summary.parentElement).not.toHaveAttribute("open");
  fireEvent.click(summary);
  expect(summary.parentElement).toHaveTextContent("Hit Dice earned 4d8 · Fixed base HP 27");
  expect(summary.parentElement).toHaveTextContent("before feature bonuses");
  const mixed={total:4,bonus:2,growth:{base:null,hold:"initial_source" as const,pools:{"6":1,"10":3}}};
  view.rerender(<CharacterSheet pending record={{...record,progression:mixed}} {...props}/>);
  expect(summary.parentElement).toHaveTextContent("1d6 + 3d10");
  expect(summary.parentElement).toHaveTextContent("Starting class unknown.");
  expect(screen.queryByText("Fixed base HP")).toBeNull();
  view.rerender(<CharacterSheet pending record={{...record,progression:{...mixed,total:3}}} {...props}/>);
  expect(screen.queryByText("Hit Dice earned")).toBeNull();
});

it.each([false,true])("reads explicit choices only from this revision (combat=%s)",combat=>{
  const record={...records[1],sheet:{...records[1].sheet,level:4,classes:"Pilot 3 / Scout 1",
    starting_class:"scout",subclasses:{pilot:"blue"}},
    progression:{total:4,bonus:2,milestones:{
      pilot:{level:3,pending:false,selected:"Blue wing",entries:[
        {level:3,title:"Beacon",repeat:false},{level:3,title:"Radar",repeat:false}]},
      scout:{level:1,pending:false,starting:true,entries:[]}}}};
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  fireEvent.click(screen.getByText("Class progression"));
  expect(screen.getByText("Blue wing").parentElement?.parentElement).toHaveTextContent("Beacon · Radar");
  expect(screen.getByText("Scout 1").parentElement).toHaveTextContent("Starting class");
  expect(screen.queryByText(/Subclass choice unavailable/)).toBeNull();
  view.rerender(<CharacterSheet pending record={records[1]} {...props}/>);
  expect(screen.queryByText("Blue wing")).toBeNull();
});

it("records a complete class list with explicit spellbook evidence and preserves printed text",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const program="8".repeat(64);
  const offer=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json({program,sources:{
    pilot:{rank:2,book:true,cantrips:1,prepared:1,options:[
      {id:"a",label:"Anchor",tier:0},{id:"b",label:"Beam",tier:1},{id:"c",label:"Current",tier:1}
    ]},scout:{rank:3,book:false,cantrips:0,prepared:1,options:[{id:"b",label:"Beam",tier:1}]}
  }}));
  const write=vi.spyOn(api,"save").mockClear().mockResolvedValueOnce(records[0]);
  const prior={...records[0],sheet:{...records[0].sheet,classes:"Pilot 2 / Scout 3",spellcasting:"Known text"}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const summary=await screen.findByText("Spell lists");
  const press=(text:string)=>fireEvent.click(screen.getByText(text));
  expect(offer).not.toHaveBeenCalled();
  fireEvent.click(summary);
  fireEvent.click(await screen.findByText("Choose Pilot spells"));
  expect(JSON.parse(String(offer.mock.calls[0][2]?.body))).toMatchObject({view:"spells",level:5,classes:prior.sheet.classes});
  expect(screen.getByText("Save new version")).toBeDisabled();
  const pick=(name:RegExp)=>fireEvent.click(screen.getByLabelText(name,{selector:'input[type="checkbox"]'}));
  press("Spellbook · 0");
  expect(screen.queryByLabelText(/^Anchor/,{selector:'input[type="checkbox"]'})).toBeNull();
  pick(/^Beam/);
  press("Preparation");
  pick(/^Anchor/);pick(/^Beam/);
  expect(screen.getByText("Use list")).toBeEnabled();
  pick(/^Beam/);press("Spellbook · 1");pick(/^Beam/);press("Preparation");pick(/^Beam/);
  press("Selected");
  expect(screen.queryByLabelText(/^Current/,{selector:'input[type="checkbox"]'})).toBeNull();
  press("Show all");
  expect(screen.getByText("Use list")).toBeDisabled();
  press("Add 1 prepared spell to book");
  press("Spellbook · 1");press("Selected");
  expect(screen.getByLabelText(/^Beam/,{selector:'input[type="checkbox"]'})).toBeChecked();
  expect(screen.queryByLabelText(/^Current/,{selector:'input[type="checkbox"]'})).toBeNull();
  press("Preparation");
  pick(/^Beam/);pick(/^Current/);
  expect(screen.getByText("Use list")).toBeDisabled();
  press("Add 1 prepared spell to book");
  press("Use list");press("Choose Scout spells");pick(/^Beam/);press("Use list");
  expect(screen.getByText("Pilot spellbook · c").parentElement).toHaveTextContent("— → Recorded");
  press("Edit Pilot spells");
  const current=screen.getByLabelText(/^Current/,{selector:'input[type="checkbox"]'});
  fireEvent.click(current);
  fireEvent.keyDown(current,{key:"Escape"});
  expect(screen.getByText("Edit Pilot spells")).toHaveFocus();
  press("Edit Pilot spells");
  expect(screen.getByLabelText(/^Current/,{selector:'input[type="checkbox"]'})).toBeChecked();
  press("Cancel");
  press("Save new version");
  await waitFor(()=>expect(write).toHaveBeenCalledTimes(1));
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  const sheet=JSON.parse(body.split("\n")[0]).sheet;
  expect(sheet.spellcasting).toBe("Known text");
  expect(sheet.spell_rosters).toEqual({
    pilot:{rank:2,program,prepared:["c"],collection:["b","c"],cantrips:["a"]},
    scout:{rank:3,program,prepared:["b"],cantrips:[]}
  });
  write.mockRestore();offer.mockRestore();
});

it("offers authorized choices on demand and saves only explicit observations",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const offer=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json([
    {key:"pilot",level:3,options:{blue:"Blue wing"}},{key:"scout",level:2,options:{}}
  ]));
  const write=vi.spyOn(api,"save").mockClear()
    .mockRejectedValueOnce(new api.InvalidSheet("Couldn’t verify class choices."))
    .mockResolvedValueOnce(records[0]);
  const prior={...records[0],sheet:{...records[0].sheet,classes:"Pilot 3 / Scout 2"}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const summary=await screen.findByText("Class choices");
  expect(offer).not.toHaveBeenCalled();
  fireEvent.click(summary);
  const choice=await screen.findByLabelText("Blue wing");
  expect(offer.mock.calls[0][1]).toBe("/class-options");
  expect(JSON.parse(String(offer.mock.calls[0][2]?.body))).toEqual({level:5,classes:"Pilot 3 / Scout 2",native_world_id:"space",binding_version:1});
  expect(choice).not.toBeChecked();
  expect(screen.getByLabelText("Starting class")).toHaveValue("");
  fireEvent.click(choice);
  fireEvent.change(screen.getByLabelText("Starting class"),{target:{value:"scout"}});
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(write).toHaveBeenCalledTimes(1));
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  expect(JSON.parse(body.split("\n")[0]).sheet).toMatchObject({starting_class:"scout",subclasses:{pilot:"blue"}});
  await screen.findByText("Couldn’t verify class choices.");
  expect(choice).toBeChecked();
  expect(screen.getByLabelText("Starting class")).toHaveValue("scout");
  fireEvent.click(screen.getByText("Clear class choices"));
  expect(choice).not.toBeChecked();
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(write).toHaveBeenCalledTimes(2));
  expect(write.mock.calls[1][1]).not.toBe(write.mock.calls[0][1]);
  write.mockRestore();offer.mockRestore();
});

it("discards a late menu after a rank edit and allows clearing stale choices",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  let finish!:(v:Response)=>void;
  const late=new Promise<Response>(resolve=>{finish=resolve;});
  const offer=vi.spyOn(api,"api").mockClear().mockReturnValueOnce(late)
    .mockResolvedValueOnce(Response.json([{key:"scout",level:5,options:{}}]));
  const prior={...records[0],sheet:{...records[0].sheet,classes:"Pilot 5",subclasses:{pilot:"blue"}}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  fireEvent.click(await screen.findByText("Class choices · recorded"));
  await waitFor(()=>expect(offer).toHaveBeenCalledTimes(1));
  fireEvent.change(screen.getByLabelText("Class & level"),{target:{value:"Scout 5"}});
  expect(offer.mock.calls[0][2]?.signal?.aborted).toBe(true);
  fireEvent.click(screen.getByText("Class choices · recorded"));
  await screen.findByText(/don’t fit/);
  finish(Response.json([{key:"pilot",level:5,options:{blue:"Blue wing"}}]));
  fireEvent.click(screen.getByText("Clear class choices"));
  expect(screen.queryByText("Blue wing")).toBeNull();
  expect(screen.getByText("Class choices")).toBeTruthy();
  offer.mockRestore();
});
it.each([false,true])("keeps the printed save and shows one class value for overlapping sources (combat=%s)",combat=>{
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const sheet={...records[1].sheet,level:16,saves:{wis:9,str:1,cha:6}};
  const record={...records[1],sheet,progression:{total:16,bonus:5,training:{values:{
    wis:{value:7,sources:{table:"pilot",skill:"scout"}},
    str:{value:1,sources:{}},dex:{value:4,sources:{table:"pilot"}},
    cha:{value:null,sources:{skill:"scout"}}
  }}}};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  const section=screen.getByText("Saving throws & skills");
  fireEvent.click(section);
  expect(section.parentElement).toHaveTextContent("Pilot + Scout");
  expect(section.parentElement).toHaveTextContent("Sheet +9 · Class +7");
  expect(section.parentElement).toHaveTextContent("Class +4");
  expect(screen.getByText("Sheet +6").parentElement).toHaveTextContent("CHA · Scout");
  view.rerender(<CharacterSheet pending record={{...record,progression:{total:16,bonus:5,training:{hold:"initial_source"}}}} {...props}/>);
  expect(section.parentElement).toHaveTextContent("Showing sheet saves only.");
  expect(section.parentElement).not.toHaveTextContent("Class +7");
  expect(section.parentElement).toHaveTextContent("+9");
});

it("builds from observed dice once, requires applying edits, and detaches manual corrections",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const axes=["strength","dexterity","constitution","intelligence","wisdom","charisma"];
  const delta=Object.fromEntries(axes.map((a,i)=>[a,i===0?1:0]));
  const program="b".repeat(64);
  const entry={program,method:"roll",domain:"pilot",delta,rolls:axes.map(()=>[1,2])};
  const profile={program,axes,domains:{pilot:{label:"Pilot",adjustments:[delta]}},
    methods:{array:{values:[8,9,10,11,12,13]},budget:{costs:{8:0},budget:5},roll:{count:2,sides:3,keep:1}}};
  let finish!:(r:Response)=>void;
  const late=new Promise<Response>(resolve=>{finish=resolve;});
  const result={starting_scores:{...entry,base:Object.fromEntries(axes.map(a=>[a,2]))},
    background:"Pilot",abilities:{str:3,dex:2,con:2,int:2,wis:2,cha:2},remaining:null};
  const offer=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json(profile)).mockReturnValueOnce(late)
    .mockResolvedValueOnce(Response.json(result));
  const write=vi.spyOn(api,"save").mockClear().mockResolvedValueOnce(records[0]);
  const prior={...records[0],sheet:{...records[0].sheet,level:1,background:"Pilot",classes:"Pilot 1"}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const summary=await screen.findByText("Build starting scores");
  expect(offer).not.toHaveBeenCalled();
  fireEvent.click(summary);
  fireEvent.click(await screen.findByText("Rolled"));
  expect(screen.getByText("Save new version")).toBeDisabled();
  const fill=()=>{
    fireEvent.change(screen.getByLabelText("Increases"),{target:{value:"0"}});
    for(const a of axes)fireEvent.change(screen.getByLabelText(a+" dice"),{target:{value:"1 2"}});
    fireEvent.click(screen.getByText("Apply scores"));
  };
  fill();
  await waitFor(()=>expect(offer).toHaveBeenCalledTimes(2));
  expect(offer.mock.calls[1][1]).toBe("/starting-scores");
  expect(JSON.parse(String(offer.mock.calls[1][2]?.body)).entry).toEqual(entry);
  fireEvent.click(screen.getByText("Discard"));
  finish(Response.json(result));
  expect(offer.mock.calls[1][2]?.signal?.aborted).toBe(true);
  fireEvent.click(screen.getByText("Rolled"));
  fill();
  await screen.findByText(/STR 3 · DEX 2/);
  expect(screen.queryByText(/object Object/)).toBeNull();
  expect(write).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Ability values"));
  fireEvent.change(screen.getAllByLabelText("str")[0],{target:{value:"5"}});
  expect(screen.queryByText("Keep values as manual scores")).toBeNull();
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(write).toHaveBeenCalledTimes(1));
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  const saved=JSON.parse(body.split("\n")[0]).sheet;
  expect(saved.abilities.str).toBe(5);
  expect(saved.starting_scores).toBeUndefined();
  write.mockRestore();offer.mockRestore();
});

it("applies explicit skill choices only, including an overlapping background grant",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const ids={program:"a".repeat(64),owner:"fighter",domain:"soldier"};
  const menu={...ids,allowed:["skill_athletics","skill_insight","skill_perception"],fixed:["skill_athletics"],
    labels:{skill_athletics:"Athletics",skill_insight:"Insight",skill_perception:"Perception"},count:2};
  const offer=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json(menu));
  const write=vi.spyOn(api,"save").mockClear().mockResolvedValueOnce(records[0]);
  const prior={...records[0],sheet:{...records[0].sheet,level:1,background:"Soldier",classes:"Fighter 1"}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const summary=await screen.findByText("Starting skills");
  expect(offer).not.toHaveBeenCalled();
  fireEvent.click(summary);
  summary.closest("dialog")!.open=true;
  const panel=within(summary.parentElement!);
  fireEvent.click(await panel.findByRole("checkbox",{name:"Insight"}));
  expect(offer.mock.calls[0][1]).toBe("/starting-skills");
  expect(screen.getByText("Save new version")).toBeDisabled();
  expect(panel.getByText("Apply skills · 1/2")).toBeDisabled();
  fireEvent.click(panel.getByText("Discard skills"));
  expect(screen.getByText("Save new version")).toBeEnabled();
  fireEvent.click(panel.getByRole("checkbox",{name:"Insight"}));
  fireEvent.click(panel.getByRole("checkbox",{name:/Athletics.*Soldier/}));
  expect(panel.getByRole("checkbox",{name:"Perception"})).toBeDisabled();
  fireEvent.click(panel.getByText("Apply skills · 2/2"));
  expect(write).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(write).toHaveBeenCalledTimes(1));
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  const saved=JSON.parse(body.split("\n")[0]).sheet;
  expect(saved.starting_skills).toEqual({...ids,selected:["skill_athletics","skill_insight"]});
  expect(saved.skills).toEqual(prior.sheet.skills);
  write.mockRestore();offer.mockRestore();
});

it.each([false,true])("retains printed skills and discards stale class comparisons (combat=%s)",combat=>{
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const sheet={...records[1].sheet,level:1,skills:{Athletics:6},starting_skills:{
    owner:"fighter",program:"a".repeat(64),domain:"soldier",selected:["skill_athletics","skill_insight"]}};
  const record={...records[1],sheet,progression:{total:1,bonus:2,
    training_awards:[{label:"Course",rank:0,items:["Dice"]}],training_pending:true,
    core_skills:{Athletics:{value:4,sources:["Fighter","Soldier"]},Insight:{value:3,sources:["Fighter"]}}}};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  const section=screen.getByText("Saving throws & skills");
  fireEvent.click(section);
  expect(section.parentElement).toHaveTextContent("Course · Origin · Dice");
  expect(section.parentElement).toHaveTextContent("Subclass training awaits");
  expect(section.parentElement).toHaveTextContent("Athletics · Fighter + Soldier");
  expect(section.parentElement).toHaveTextContent("Sheet +6 · Core +4");
  expect(section.parentElement).toHaveTextContent("Core +3");
  view.rerender(<CharacterSheet pending record={{...record,progression:{...record.progression,total:2}}} {...props}/>);
  expect(section.parentElement).toHaveTextContent("Showing recorded skills.");
  expect(section.parentElement).not.toHaveTextContent("Core +4");
  expect(section.parentElement).toHaveTextContent("+6");
});

it("detaches skill choices if the background changed while temporarily hiding levels",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const prior={...records[0],sheet:{...records[0].sheet,level:1,background:"Soldier",classes:"Fighter 1",
    starting_skills:{program:"a".repeat(64),owner:"fighter",domain:"soldier",selected:["skill_athletics","skill_insight"]}}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  await screen.findByText("Starting skills · recorded");
  fireEvent.click(screen.getByLabelText("This sheet has no level"));
  fireEvent.click(screen.getByText("Other saved fields"));
  fireEvent.change(screen.getByLabelText("Background"),{target:{value:"Sage"}});
  fireEvent.click(screen.getByLabelText("This sheet has no level"));
  expect(screen.queryByText("Starting skills · recorded")).toBeNull();
  expect(screen.getByLabelText("Background")).toHaveValue("Sage");
});

it("uses earned choices in order, retaining the reported feat through Back and a failed check",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const prior={...records[0],sheet:{...records[0].sheet,level:2,background:"Sage",species:"Human",classes:"Wizard 2"}};
  const menu={program:"a".repeat(64),owner:"wizard",domain:"sage",allowed:["skill_arcana"],fixed:["skill_history"],
    labels:{skill_arcana:"Arcana",skill_history:"History",tool:"Dice"},count:1,
    grants:"f".repeat(64),electives:{course:{label:"Course",repeatable:true}}};
  const human={id:["lineage",0,""],label:"Human",count:1,allowed:["skill_history"]};
  const reply=(next:unknown)=>Response.json({next});
  let finish!:()=>void;
  const last=new Promise<void>(resolve=>{finish=resolve;});
  const offer=vi.spyOn(api,"api").mockClear().mockImplementation(async(_w,path,init)=>{
    if(path!=="/starting-skills")return Response.json([]);
    const {starting_skills:p,electives}=JSON.parse(String(init?.body));
    if(!p)return Response.json(menu);
    if(!p.grants.awards.length)return reply(human);
    if(p.grants.awards.length===1)return reply({id:electives[0],label:"Course",count:1,allowed:["tool"]});
    if(p.grants.awards.length===2)return reply({id:["scholar",2,""],label:"Scholar",count:1,allowed:["skill_history"]});
    await last;
    return Response.json({complete:{training_pending:false}});
  });
  const write=vi.spyOn(api,"save").mockClear().mockResolvedValueOnce(records[0]);
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const summary=await screen.findByText("Starting skills");
  summary.closest("dialog")!.open=true;
  fireEvent.click(summary);
  const panel=within(summary.parentElement!);
  const select=async(name:string)=>fireEvent.click(await panel.findByRole("checkbox",{name}));
  const next=()=>fireEvent.click(panel.getByText("Continue · 1/1"));
  await select("Arcana");
  fireEvent.click(panel.getByText("Other training"));
  fireEvent.click(panel.getByText("+ Course"));
  fireEvent.change(panel.getByRole("combobox"),{target:{value:"1"}});
  expect(screen.getByLabelText("Species")).toBeDisabled();
  offer.mockRejectedValueOnce(new Error("Connection failed"));
  next();await panel.findByRole("alert");
  next();await select("History");next();
  await select("Dice");
  fireEvent.click(panel.getByText("Back"));
  expect(panel.getByRole("checkbox",{name:"History"})).toBeChecked();
  next();await select("Dice");next();
  await panel.findByText("Scholar");
  expect(screen.getByText("Save new version")).toBeDisabled();
  await select("History");next();
  await panel.findByText("Checking…");
  fireEvent.change(screen.getByLabelText("Current HP"),{target:{value:"6"}});
  finish();
  await screen.findByText("Starting skills · recorded");
  expect(screen.getByLabelText("Current HP")).toHaveValue(6);
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(write).toHaveBeenCalledOnce());
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  const saved=JSON.parse(body.split("\n")[0]).sheet;
  expect(saved.current_hp).toBe(6);
  expect(saved.starting_skills.grants).toEqual({program:menu.grants,awards:[
    {source:"lineage",rank:0,witness:"",selected:["skill_history"]},
    {source:"course",rank:1,witness:expect.stringMatching(/.+/),selected:["tool"]},
    {source:"scholar",rank:2,witness:"",selected:["skill_history"]}]});
  expect(saved.skills).toEqual(prior.sheet.skills);
  write.mockRestore();offer.mockRestore();
});

it("checks past scores, binds awarded training and keeps concurrent edits",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const prior={...records[0],sheet:{...records[0].sheet,level:4,background:"Sage",species:"Human",classes:"Wizard 4"}};
  const identity={program:"b".repeat(64),owner:"wizard",domain:"sage",species:"Human"};
  const earned=[["course",0,"extra@0"]];
  const fixed={source:"Sage",rank:0,label:"Magic Initiate",variant:"Wizard"};
  const start={identity,origin:true,feats:[fixed],electives:[]};
  const menu={program:"a".repeat(64),owner:"wizard",domain:"sage",allowed:["skill_arcana"],fixed:["skill_history"],
    labels:{skill_arcana:"Arcana",skill_history:"History"},count:1,earned,
    grants:"f".repeat(64),electives:{course:{label:"Course",repeatable:true}}};
  let finish!:()=>void;
  const last=new Promise<void>(resolve=>{finish=resolve;});
  const offer=vi.spyOn(api,"api").mockClear().mockImplementation(async(_w,path,init)=>{
    if(path==="/starting-skills")return Response.json(menu);
    if(path!=="/elective-choices")return Response.json([]);
    const {elective_choices:p,checking}=JSON.parse(String(init?.body));
    if(!p?.choices.length)return Response.json({...start,next:{source:"extra",label:"Human",rank:0,
      allowed:[{key:"course",label:"Course",variants:[]}],missing:[]}});
    if(p.choices.length===1)return Response.json({...start,next:{source:"later",label:"Choice",rank:4,
      allowed:checking?[{key:"lift",label:"Lift",variants:["Strong","Swift"]}]:[],
      missing:checking?[]:[{label:"Lift",minimum:13,axes:["str"]}]}});
    await last;
    return Response.json({...start,electives:earned});
  });
  const write=vi.spyOn(api,"save").mockClear().mockResolvedValueOnce(records[0]);
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const summary=await screen.findByText("Feats & styles");
  summary.closest("dialog")!.open=true;
  fireEvent.click(summary);
  const panel=within(summary.parentElement!);
  fireEvent.click(panel.getByText("Choose feats"));
  fireEvent.click(await panel.findByText("Course"));
  expect(screen.getByLabelText("Species")).toBeDisabled();
  expect(screen.getByText("Save new version")).toBeDisabled();
  fireEvent.click(await panel.findByText("Lift · Level 4 scores"));
  fireEvent.change(panel.getByLabelText("STR at level 4"),{target:{value:"13"}});
  fireEvent.click(panel.getByText("Check scores"));
  fireEvent.click(await panel.findByText("Lift · Strong"));
  fireEvent.change(screen.getByLabelText("Current HP"),{target:{value:"5"}});
  finish();
  fireEvent.click(await panel.findByText("Apply feats"));
  fireEvent.click(screen.getByText("Starting skills"));
  await screen.findByText("Also choosing training from Course.");
  expect(screen.queryByText("Other training")).toBeNull();
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(write).toHaveBeenCalledOnce());
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  const saved=JSON.parse(body.split("\n")[0]).sheet;
  expect(saved.current_hp).toBe(5);
  expect(saved.elective_choices).toEqual({...identity,choices:[
    {source:"extra",rank:0,choice:"course"},{source:"later",rank:4,choice:"lift",variant:"Strong",scores:{str:13}}]});
  expect(saved.abilities).toEqual(prior.sheet.abilities);
  write.mockRestore();offer.mockRestore();
});

it.each([false,true])("projects earned choices only at this level (combat=%s)",combat=>{
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const sheet={...records[1].sheet,level:1,elective_choices:{
    owner:"fighter",program:"a".repeat(64),domain:"soldier",species:"Human",choices:[]}};
  const record={...records[1],sheet,progression:{total:1,bonus:2,
    feats:[{label:"Course",rank:0,source:"Background",variant:"Music"}]}};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  const section=screen.getByText("Feats & styles");
  fireEvent.click(section);
  expect(section.parentElement).toHaveTextContent("Course · Music · Background");
  view.rerender(<CharacterSheet pending record={{...record,progression:{...record.progression,total:2}}} {...props}/>);
  expect(section.parentElement).toHaveTextContent("Feat comparison unavailable.");
  expect(section.parentElement).not.toHaveTextContent("Music");
});

it.each([true,false])("keeps the starting assignment and earned split with optional gains (%s)",async withGains=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const entry={program:"c".repeat(64),method:"array" as const,domain:"sage",base:{strength:12},delta:{strength:0}};
  const prior={...records[0],sheet:{...records[0].sheet,level:1,background:"Sage",species:"Human",classes:"Wizard 1",starting_scores:entry}};
  const identity={program:"a".repeat(64),advances:"d".repeat(64),owner:"wizard",domain:"sage",species:"Human"};
  const fixed={source:"Sage",rank:0,label:"Magic Initiate",variant:"Wizard"};
  const start={identity,origin:true,feats:[fixed],electives:[]};
  const offer=vi.spyOn(api,"api").mockClear().mockImplementation(async(_w,path,init)=>{
    if(path!=="/elective-choices")return Response.json([]);
    const {elective_choices:p}=JSON.parse(String(init?.body));
    if(!p?.choices.length)return Response.json({...start,advancement:{scores:{str:12,wis:11}},next:{
      source:"later",label:"Choice",rank:4,missing:[],allowed:[{key:"lift",label:"Lift",variants:[],
        increases:[{str:1,wis:1},{str:2}],cap:20}]}});
    if(p.gains?.[1]===7)return Response.json({...start});
    const growth=p.gains?{pools:{"6":4},base:18,history:[[2,4,0,9],[3,1,0,10],[4,4,4,18]]}:undefined;
    return Response.json({...start,advancement:{scores:{str:13,wis:12},growth}});
  });
  const write=vi.spyOn(api,"save").mockClear().mockResolvedValueOnce(records[0]);
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  (await screen.findByText("Feats & styles")).closest("dialog")!.open=true;
  fireEvent.change(screen.getByLabelText("Level *"),{target:{value:"4"}});
  fireEvent.change(screen.getByLabelText("Class & level"),{target:{value:"Wizard 4"}});
  const summary=screen.getByText("Feats & styles");
  fireEvent.click(summary);
  const panel=within(summary.parentElement!);
  fireEvent.click(panel.getByText("Choose feats"));
  fireEvent.click(await panel.findByText("Lift"));
  expect(screen.getByText("Save new version")).toBeDisabled();
  fireEvent.click(panel.getByText("Back"));
  fireEvent.click(panel.getByText("Lift"));
  expect(panel.queryByText("STR +1 · WIS +1")).toBeNull();
  expect(panel.getByText("STR +2")).toBeEnabled();
  fireEvent.click(panel.getByRole("button",{name:"STR"}));
  fireEvent.click(panel.getByText("STR +1 · WIS +1"));
  fireEvent.click(await panel.findByText("Apply feats"));
  if(withGains){
    fireEvent.click(screen.getByText("HP gains"));
    const roll=screen.getByLabelText("Level 3 HP roll");
    fireEvent.change(roll,{target:{value:"0"}});
    expect(screen.getByText("Apply rolls and fixed gains")).toBeDisabled();
    expect(screen.getByText("Save new version")).toBeDisabled();
    expect(screen.getByLabelText("Level *")).toBeDisabled();
    fireEvent.click(screen.getByText("Discard gain edits"));
    expect(screen.getByText("Apply fixed gains")).toBeEnabled();
    fireEvent.change(roll,{target:{value:"7"}});
    fireEvent.click(screen.getByText("Apply rolls and fixed gains"));
    await screen.findByText(/HP history unavailable/);
    expect(screen.getByText("Save new version")).toBeDisabled();
    fireEvent.change(roll,{target:{value:"1"}});
    fireEvent.click(screen.getByText("Apply rolls and fixed gains"));
    await screen.findByText("Base HP by level · 18");
    expect(screen.getByText("Save new version")).toBeEnabled();
    expect(screen.getByText("Level 3 HP gain").parentElement).toHaveTextContent("roll 1");
  }
  for(const call of offer.mock.calls.filter(c=>c[1]==="/elective-choices")){
    const body=JSON.parse(String(call[2]?.body));
    expect(body.starting_scores).toEqual(entry);
    expect(body.checking).toBeUndefined();
  }
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(write).toHaveBeenCalledOnce());
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  const saved=JSON.parse(body.split("\n")[0]).sheet;
  expect(saved.abilities).toEqual(prior.sheet.abilities);
  expect(saved.starting_scores).toEqual(entry);
  expect(saved.max_hp).toBe(prior.sheet.max_hp);
  expect(saved.elective_choices).toEqual({...identity,...(withGains?{gains:["fixed",1,"fixed"]}:{}),choices:[
    {source:"later",rank:4,choice:"lift",increase:{str:1,wis:1}}]});
  write.mockRestore();offer.mockRestore();
});

it.each([false,true])("shows derived scores alongside the matching printed revision (combat=%s)",combat=>{
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const sheet={...records[1].sheet,level:4,elective_choices:{
    owner:"fighter",program:"a".repeat(64),advances:"c".repeat(64),domain:"soldier",species:"Human",choices:[]}};
  const record={...records[1],sheet,progression:{total:4,bonus:2,advancement:{
    scores:{str:13},modifiers:{str:1},changes:[{rank:4,label:"Lift",increase:{str:1},scores:{str:13}}]}}};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  const section=screen.getByText("Scores from advancement");
  expect(section.parentElement).toHaveTextContent("Level 4 · Lift");
  expect(section.parentElement).toHaveTextContent("STR → 13");
  view.rerender(<CharacterSheet pending record={{...record,progression:{...record.progression,total:2}}} {...props}/>);
  expect(screen.queryByText("Scores from advancement")).toBeNull();
});

it("preserves linked choices when the builder returns the same assignment in another key order",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const program="c".repeat(64);
  const entry={program,method:"array" as const,domain:"sage",base:{dexterity:10,strength:12},delta:{dexterity:1,strength:2}};
  const prior={...records[0],sheet:{...records[0].sheet,level:4,background:"Sage",species:"Human",classes:"Wizard 4",
    starting_scores:entry,elective_choices:{program,advances:program,owner:"wizard",domain:"sage",species:"Human",choices:[]},
    starting_skills:{program,owner:"wizard",domain:"sage",selected:["skill_history"]}}};
  const profile={program,axes:["strength","dexterity"],domains:{sage:{label:"Sage",adjustments:[{strength:2,dexterity:1}]}},
    methods:{array:{values:[10,12,14]},budget:{costs:{8:0},budget:5},roll:{count:2,sides:3,keep:1}}};
  const offer=vi.spyOn(api,"api").mockClear().mockImplementation(async(_w,path,init)=>{
    if(path!=="/starting-scores")return Response.json([]);
    const {entry:starting_scores}=JSON.parse(String(init?.body));
    return Response.json(starting_scores?{starting_scores,background:"Sage",abilities:{str:14,dex:11}}:profile);
  });
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const summary=await screen.findByText("Build starting scores · applied");
  summary.closest("dialog")!.open=true;
  fireEvent.click(summary);
  const value=await screen.findByLabelText("strength base");
  fireEvent.change(value,{target:{value:""}});
  fireEvent.change(value,{target:{value:"12"}});
  fireEvent.click(screen.getByText("Apply scores"));
  await waitFor(()=>expect(screen.getByText("Save new version")).toBeEnabled());
  expect(screen.getByText("Feats & styles · recorded")).toBeInTheDocument();
  expect(screen.queryByText(/Training choices removed/)).toBeNull();
  fireEvent.change(screen.getByLabelText("strength base"),{target:{value:"14"}});
  fireEvent.click(screen.getByText("Apply scores"));
  await screen.findByText(/Feat choices removed/);
  expect(screen.getByText(/Training choices removed/)).toBeInTheDocument();
  offer.mockRestore();
});

it.each([false,true])("compares HP from a complete history only on its own revision (combat=%s)",combat=>{
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const sheet={...records[1].sheet,level:4,elective_choices:{
    owner:"fighter",program:"a".repeat(64),advances:"c".repeat(64),domain:"soldier",species:"Human",choices:[],gains:[1,1,1]}};
  const growth={pools:{"6":4},base:12,history:[[2,1,0,6],[3,1,0,7],[4,1,4,12]] as [number,number,number,number][]};
  const record={...records[1],sheet,progression:{total:4,bonus:2,growth:{pools:{"6":4},base:17},
    advancement:{scores:{con:10},modifiers:{con:0},changes:[],growth}}};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  const panel=screen.getByText("Base HP by level · 12").parentElement!;
  expect(panel).toHaveTextContent("Level 4 · roll 1");
  expect(panel).toHaveTextContent("+4 credit → 12");
  expect(screen.queryByText("Fixed base HP")).toBeNull();
  view.rerender(<CharacterSheet pending record={{...record,progression:{...record.progression,advancement:undefined}}} {...props}/>);
  expect(screen.getByText(/Hit Dice earned 4d6/)).toBeInTheDocument();
  expect(screen.queryByText("Fixed base HP")).toBeNull();
  view.rerender(<CharacterSheet pending record={{...record,progression:{...record.progression,total:2}}} {...props}/>);
  expect(screen.queryByText(/Base HP by level/)).toBeNull();
  expect(screen.getByText(/Recorded HP gains unavailable/)).toBeInTheDocument();
});

it("retains saved HP rolls through feat edits and a discarded request until cleared",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const program="c".repeat(64);
  const entry={program,method:"array" as const,domain:"sage",base:{strength:12},delta:{strength:0}};
  const identity={program,advances:program,owner:"wizard",domain:"sage",species:"Human"};
  const prior={...records[0],sheet:{...records[0].sheet,level:3,background:"Sage",species:"Human",classes:"Wizard 3",
    starting_scores:entry,elective_choices:{...identity,choices:[],gains:["fixed" as const,3]}}};
  let release!:(response:Response)=>void;
  const offer=vi.spyOn(api,"api").mockClear().mockImplementation(async(_w,path,init)=>{
    if(path!=="/elective-choices")return Response.json([]);
    if(JSON.parse(String(init?.body)).elective_choices?.gains)return new Promise<Response>(r=>{release=r;});
    return Response.json({identity,origin:true,feats:[{source:"Sage",rank:0,label:"Initiate"}],electives:[]});
  });
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const summary=await screen.findByText("Feats & styles · recorded");
  summary.closest("dialog")!.open=true;
  fireEvent.click(summary);
  fireEvent.click(within(summary.parentElement!).getByText("Choose again"));
  fireEvent.click(await screen.findByText("Apply feats"));
  fireEvent.click(screen.getByText("HP gains · recorded"));
  const input=screen.getByLabelText("Level 3 HP roll");
  expect(input).toHaveValue("3");
  fireEvent.change(input,{target:{value:"4"}});
  fireEvent.click(screen.getByText("Apply rolls and fixed gains"));
  expect(screen.getByText("Checking gains…")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Discard gain edits"));
  release(Response.json({advancement:{growth:{base:50,history:[[],[]]}}}));
  await waitFor(()=>expect(screen.getByText("Save new version")).toBeEnabled());
  expect(input).toHaveValue("3");
  expect(screen.queryByText(/Base HP by level/)).toBeNull();
  expect(screen.queryByText("Level 3 HP gain")).toBeNull();
  fireEvent.click(screen.getByText("Clear gains"));
  expect(screen.getByText("HP gains removed from this revision.")).toBeInTheDocument();
  expect(screen.getByText("Level 3 HP gain").parentElement).toHaveTextContent("roll 3 → —");
  offer.mockRestore();
});

it("compares individual class entries even when only the reported score changed",()=>{
  const sheet=(int:number,last:string)=>({...records[0].sheet,
    class_path:{order:["pilot","scout",last],observations:[{rank:2,scores:{int}}]}});
  const {container}=render(<Changes before={sheet(12,"pilot")} after={sheet(13,"scout")}/>);
  expect(container).toHaveTextContent("Before level 2 · INT 12 → 13");
  expect(container).toHaveTextContent("Level 3 class pilot → scout");
  expect(container).not.toHaveTextContent(/undefined|object Object/);
});

function comparedOrder(met:boolean|null):import("./api").Timeline{
  return {minimum:11,steps:[[1,"pilot",1,2],[2,"scout",1,2],[3,"pilot",2,2]],
    entries:[{level:2,met,checks:{
      pilot:{mode:"any",fields:["strength","dexterity"],met},
      scout:{mode:"all",fields:["intelligence"],met}
    }}]};
}

it.each([true,false])("shares class history and never applies it to an earlier sheet (Combat %s)",combat=>{
  const path={order:["pilot","scout","pilot"],observations:[{rank:2,scores:{int:10}}]};
  const record={...records[0],sheet:{...records[0].sheet,level:3,classes:"Pilot 2 / Scout 1",class_path:path},
    progression:{total:3,bonus:2,class_path:comparedOrder(false)}};
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  fireEvent.click(screen.getByText("Level order"));
  expect(screen.getByText("Pilot 1 → Scout 1 → Pilot 2")).toBeVisible();
  expect(screen.getByText("Scout · INT ≥ 11 · Unmet")).toBeVisible();
  expect(screen.getByText("INT 10")).toBeVisible();
  view.rerender(<CharacterSheet pending record={{...record,progression:undefined}} {...props}/>);
  expect(screen.getByText("Entry comparisons unavailable.")).toBeVisible();
  expect(screen.queryByText(/Unmet/)).toBeNull();
  view.rerender(<CharacterSheet pending record={records[1]} {...props}/>);
  expect(screen.queryByText("Level order")).toBeNull();
});

it("checks just the historical scores, isolates draft edits and clears stale orders",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const query=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json([
    {key:"pilot",level:2,options:{}},{key:"scout",level:1,options:{}}
  ])).mockResolvedValueOnce(Response.json(comparedOrder(null)))
    .mockResolvedValueOnce(Response.json(comparedOrder(null))).mockRejectedValueOnce(Error("Check interrupted"))
    .mockResolvedValueOnce(Response.json(comparedOrder(false)));
  const write=vi.spyOn(api,"save").mockClear().mockRejectedValueOnce(new api.InvalidSheet("Try this again."));
  const prior={...records[0],sheet:{...records[0].sheet,level:3,classes:"Scout 1 / Pilot 2",abilities:{int:20}}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const click=(name:string)=>fireEvent.click(screen.getByText(name));
  const summary=await screen.findByText("Class choices");
  summary.closest("dialog")!.open=true;
  fireEvent.click(summary);
  const select=await screen.findByLabelText("Starting class");
  expect(screen.queryByText("Record level order")).toBeNull();
  fireEvent.change(select,{target:{value:"pilot"}});
  click("Record level order");
  expect(select).toBeDisabled();
  expect(screen.getByText("Save new version")).toBeDisabled();
  click("Pilot · 1 left");
  click("Back one level");
  click("Scout · 1 left");
  click("Pilot · 1 left");
  expect(await screen.findByText("Scout · INT ≥ 11 · Unknown")).toBeVisible();
  const score=screen.getByLabelText("Level 2 INT before entry");
  expect(score).toHaveValue(null);
  fireEvent.change(score,{target:{value:"31"}});
  click("Back one level");
  click("Pilot · 1 left");
  const restored=await screen.findByLabelText("Level 2 INT before entry");
  expect(restored).toHaveValue(31);
  expect(JSON.parse(String(query.mock.calls[2][2]?.body)).class_path.observations).toEqual([]);
  expect(screen.queryByText("Use order")).toBeNull();
  fireEvent.change(restored,{target:{value:"10"}});
  expect(screen.queryByText("Use order")).toBeNull();
  click("Check scores");
  fireEvent.click(await screen.findByText("Retry check"));
  await screen.findByText("Scout · INT ≥ 11 · Unmet");
  const path={order:["pilot","scout","pilot"],observations:[{rank:2,scores:{int:10}}]};
  expect(JSON.parse(String(query.mock.calls[4][2]?.body))).toEqual({level:3,classes:prior.sheet.classes,
    native_world_id:"space",binding_version:1,class_path:path});
  click("Use order");
  expect(select).toBeEnabled();
  click("Save new version");
  await screen.findByText("Try this again.");
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  expect(JSON.parse(body.split("\n")[0]).sheet.class_path).toEqual(path);
  query.mockImplementationOnce(()=>new Promise(()=>{}));
  click("Edit level order");
  click("Cancel order");
  expect(query.mock.calls[5][2]?.signal?.aborted).toBe(true);
  expect(screen.getByText("Edit level order")).toBeEnabled();
  fireEvent.change(select,{target:{value:"scout"}});
  expect(screen.queryByText("Edit level order")).toBeNull();
  expect(screen.getByText("Record level order")).toBeEnabled();
  query.mockRestore();write.mockRestore();
});

it("binds feat requests to the observed order and clears them if the order is removed",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const path={order:["pilot","scout","pilot"],observations:[{rank:2,scores:{int:13}}]};
  const prior={...records[0],sheet:{...records[0].sheet,level:3,classes:"Pilot 2 / Scout 1",species:"Human",
    background:"Yard",starting_class:"pilot",class_path:path}};
  const identity={program:"d".repeat(64),species:"Human",owner:"pilot",domain:"yard"};
  const award={label:"Scout 1 · Style",source:"style",rank:2,missing:[],allowed:[{key:"rescue",label:"Rescue",variants:[]}]};
  const base={identity,origin:false,feats:[{label:"Ready",source:"Yard",rank:0}],electives:[]};
  const ask=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json({...base,next:award}))
    .mockResolvedValueOnce(Response.json({...base,feats:[...base.feats,{label:"Rescue",rank:2,source:award.label}]}))
    .mockResolvedValueOnce(Response.json([{key:"pilot",level:2,options:{}},{key:"scout",level:1,options:{}}]));
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const open=await screen.findByText("Feats & styles");
  open.closest("dialog")!.open=true;
  fireEvent.click(open);
  const panel=within(open.parentElement!);
  fireEvent.click(panel.getByText("Choose feats"));
  expect(await panel.findByText("Scout 1 · Style · Level 2")).toBeVisible();
  fireEvent.click(panel.getByText("Rescue"));
  fireEvent.click(await panel.findByText("Apply feats"));
  expect(JSON.parse(String(ask.mock.calls[1][2]?.body))).toMatchObject({class_path:path,starting_class:"pilot",
    elective_choices:{...identity,choices:[{source:"style",rank:2,choice:"rescue"}]}});
  expect(screen.getByText("Feats & styles · recorded")).toBeVisible();
  expect(screen.getByText("Starting skills")).toBeVisible();
  expect(screen.getByText("Build starting scores")).toBeVisible();
  fireEvent.click(screen.getByText("Skill values"));
  fireEvent.change(screen.getByLabelText("Arcana"),{target:{value:"3"}});
  expect(screen.getByLabelText("Arcana")).toHaveValue(3);
  expect(ask).toHaveBeenCalledTimes(2);
  fireEvent.click(screen.getByText("Class choices · recorded"));
  fireEvent.click(await screen.findByText("Clear order"));
  expect(screen.getByText("Feats & styles")).toBeVisible();
  expect(screen.queryByText("Clear feats")).toBeNull();
  ask.mockRestore();
});

it.each([true,false])("separates reported and earned entries, preserving the gain source (Combat %s)",combat=>{
  const path={order:["pilot","scout","pilot"],observations:[{rank:2,scores:{int:10}}]};
  const s={...records[0].sheet,classes:"Pilot 2 / Scout 1",level:3,class_path:path,starting_class:"pilot",
    elective_choices:{program:"a",advances:"b",owner:"pilot",domain:"yard",species:"Human",choices:[],gains:[4,3]}};
  const progression={total:3,bonus:2,class_path:comparedOrder(false),advancement:{
    scores:{int:13},modifiers:{int:1},changes:[],entries:comparedOrder(true).entries,
    growth:{pools:{"8":2,"6":1},base:16,history:[[2,4,0,13],[3,3,0,16]] as [number,number,number,number][]}}};
  const record={...records[0],sheet:s,progression};
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  fireEvent.click(screen.getByText("Level order"));
  expect(screen.getByText("Level 2 · Scout entry from advancement · Met")).toBeVisible();
  expect(screen.getByText("Scout · INT ≥ 11 · Unmet")).toBeVisible();
  fireEvent.click(screen.getByText("Base HP by level · 16"));
  expect(screen.getByText("Level 2 · Scout · roll 4")).toBeVisible();
  view.rerender(<CharacterSheet pending record={{...record,progression:undefined}} {...props}/>);
  expect(screen.queryByText(/entry from advancement/)).toBeNull();
  expect(screen.queryByText(/Scout · roll/)).toBeNull();
});

it("sends the acquisition order with HP rolls",async()=>{
  const api=await import("./api");
  const {GainChoices}=await import("./GainChoices");
  const path={order:["pilot","scout"],observations:[]};
  const sheet={...records[0].sheet,level:2,classes:"Pilot 1 / Scout 1",starting_class:"pilot",class_path:path,
    starting_scores:{program:"c",method:"array" as const,domain:"yard",base:{int:12},delta:{int:1}},
    elective_choices:{program:"a",advances:"b",owner:"pilot",domain:"yard",species:"Human",choices:[]}};
  const ask=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json({
    advancement:{growth:{base:15,history:[[2,5,0,15]]}}}));
  const set=vi.fn();
  render(<GainChoices world="test" catalog={data} sheet={sheet} set={set} mark={vi.fn()}/>);
  fireEvent.click(screen.getByText("HP gains"));
  fireEvent.change(screen.getByLabelText("Level 2 HP roll"),{target:{value:"5"}});
  fireEvent.click(screen.getByText("Apply rolls"));
  await waitFor(()=>expect(set).toHaveBeenCalledWith([5]));
  expect(JSON.parse(String(ask.mock.calls[0][2]?.body))).toMatchObject({class_path:path,starting_class:"pilot",
    elective_choices:{gains:[5]}});
  ask.mockRestore();
});

it("asks for training in earned order and clears it when the path changes",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const path={order:["pilot","scout","pilot"],observations:[]};
  const prior={...records[0],sheet:{...records[0].sheet,level:3,classes:"Pilot 2 / Scout 1",species:"Human",
    background:"Yard",starting_class:"pilot",class_path:path}};
  const menu={program:"a".repeat(64),owner:"pilot",domain:"yard",count:1,fixed:["watch"],allowed:["nav"],
    labels:{nav:"Navigation",radio:"Radio",watch:"Watch"},grants:"b".repeat(64),electives:{}};
  const requests:Record<string,unknown>[]=[];
  const offer=vi.spyOn(api,"api").mockClear().mockImplementation(async(_w,url,init)=>{
    if(url!=="/starting-skills")return Response.json([{key:"pilot",level:2,options:{}},{key:"scout",level:1,options:{}}]);
    const request=JSON.parse(String(init?.body));
    requests.push(request);
    if(!request.starting_skills)return Response.json(menu);
    if(!request.starting_skills.grants.awards.length)return Response.json({
      next:{id:["join",2,""],label:"Scout · Course",count:1,allowed:["radio"]}});
    return Response.json({complete:{training_pending:false}});
  });
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  const summary=await screen.findByText("Starting skills");
  summary.closest("dialog")!.open=true;
  fireEvent.click(summary);
  const panel=within(summary.parentElement!);
  expect(await panel.findByText(/Choose 1 from Pilot\./)).toBeVisible();
  fireEvent.click(panel.getByRole("checkbox",{name:"Navigation"}));
  fireEvent.click(panel.getByText("Continue · 1/1"));
  expect(await panel.findByText("Scout · Course")).toBeVisible();
  fireEvent.click(panel.getByRole("checkbox",{name:"Radio"}));
  fireEvent.click(panel.getByText("Continue · 1/1"));
  await screen.findByText("Starting skills · recorded");
  expect(requests).toHaveLength(3);
  for(const request of requests)expect(request).toMatchObject({class_path:path,starting_class:"pilot"});
  expect(requests[2]).toMatchObject({starting_skills:{grants:{awards:[{source:"join",rank:2,witness:"",selected:["radio"]}]}}});
  fireEvent.click(screen.getByText("Class choices · recorded"));
  fireEvent.click(await screen.findByText("Clear order"));
  expect(screen.getByText("Starting skills")).toBeVisible();
  expect(screen.queryByText("Starting skills · recorded")).toBeNull();
  offer.mockRestore();
});

it.each(["refresh","advance"])("compares only an explicit %s against the saved class set",async event=>{
  const {SpellChoices}=await import("./SpellChoices");
  const client=await import("./api");
  const program="1".repeat(64);
  const before={program,rank:event==="advance"?1:2,cantrips:["a"],prepared:["b"]};
  const after={program,rank:2,cantrips:["c"],prepared:["b"]};
  const sheet={...records[0].sheet,classes:"Pilot 2",level:2,spell_rosters:{pilot:after}};
  const read=vi.spyOn(client,"api").mockClear()
    .mockResolvedValueOnce(Response.json({program,sources:{pilot:{
      rank:2,cantrips:1,prepared:1,book:false,options:[
        {id:"a",label:"Anchor",tier:0},{id:"c",label:"Current",tier:0},{id:"b",label:"Beam",tier:1}],
      change:{event:"refresh",limit:"all"},cantrip_change:{event:"advance",limit:"one"}}}}))
    .mockResolvedValueOnce(Response.json({prepared:{within_limit:true,removed:0,allowance:1,growth:0},
      cantrips:{within_limit:false,removed:1,allowance:0,growth:0}}));
  const set=vi.fn();
  const view=render(<SpellChoices world="test" sheet={sheet} set={set} mark={vi.fn()} catalog={data} priorRecord={{...records[0],sheet:{...sheet,spell_rosters:{pilot:before}}}}/>);
  fireEvent.click(screen.getByText(/Spell lists/));
  const button=await screen.findByText(event==="advance"?"Check Pilot level gain":"Check Long Rest");
  expect(read).toHaveBeenCalledTimes(1);
  fireEvent.click(button);
  expect(await screen.findByRole("alert")).toHaveTextContent("Cantrips · 1 replaced, 0 allowed · Over limit");
  expect(JSON.parse(String(read.mock.calls[1][2]?.body))).toMatchObject({
    view:"compare_spells",owner:"pilot",moment:event,before,after,native_world_id:"space",binding_version:1
  });
  expect(set).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Edit Pilot spells"));
  expect(screen.queryByText(/Over limit/)).toBeNull();
  expect(screen.getByText("When you gain a Pilot level, you can replace up to one cantrip.")).toBeVisible();
  expect(screen.getByText("After a Long Rest, you can replace any number of prepared spells.")).toBeVisible();
  fireEvent.click(screen.getByText("Cancel"));
  let finish!:(reply:Response)=>void;
  const delayed=new Promise<Response>(resolve=>{finish=resolve;});
  read.mockImplementationOnce(()=>delayed);
  fireEvent.click(screen.getByText(event==="advance"?"Check Pilot level gain":"Check Long Rest"));
  const signal=read.mock.calls[2][2]?.signal;
  expect(signal?.aborted).toBe(false);
  const revised={...sheet,spell_rosters:{pilot:before}};
  view.rerender(<SpellChoices world="test" sheet={revised} set={set} mark={vi.fn()} catalog={data} priorRecord={{...records[0],sheet:{...sheet,spell_rosters:{pilot:before}}}}/>);
  expect(signal?.aborted).toBe(true);
  const {act}=await import("@testing-library/react");
  await act(async()=>{
    finish(Response.json({prepared:{within_limit:true,removed:0,allowance:1,growth:0},
      cantrips:{within_limit:false,removed:1,allowance:0,growth:0}}));
    await delayed;
  });
  expect(screen.queryByText(/Compared with saved list|Over limit|^Check /)).toBeNull();
  expect(read).toHaveBeenCalledTimes(3);
  read.mockRestore();
});

it.each([false,true])("keeps each always-prepared source independent of action offers (combat=%s)",combat=>{
  const action=vi.fn();
  const show=(total:number)=><Spells raw="" combat={combat} action={action} record={{
    ...records[0],sheet:{...records[0].sheet,level:8},
    progression:{total,bonus:3,fixed_lists:{
      cleric:[{title:"Life Domain Spells",spells:["Aid"]}],
      paladin:[{title:"Oath of Devotion Spells",spells:["Aid"]}]}
    }
  }}/>;
  const view=render(show(8));
  fireEvent.click(screen.getByText("Cleric · Always prepared"));
  fireEvent.click(screen.getByText("Paladin · Always prepared"));
  expect(screen.getAllByRole("button",{name:"Aid"})).toHaveLength(2);
  expect(screen.getByText("Life Domain Spells")).toBeVisible();
  expect(screen.getByText("Oath of Devotion Spells")).toBeVisible();
  expect(action).not.toHaveBeenCalled();
  view.rerender(show(7));
  expect(screen.queryByText("Aid")).toBeNull();
});

it.each([false,true])("shows local spellbook gains apart from prepared and castable spells (combat=%s)",async combat=>{
  const action=vi.fn();
  const gain={level:3,title:"Savant",optional:false,count:2,unresolved:false,groups:[0]};
  const book={level:3,pending:false,groups:[{tier:2,names:["Gust of Wind"]}],gains:[
    {...gain,level:2,title:"Study"},gain,{...gain,optional:true,count:1,unresolved:true,groups:[]}
  ]};
  const view=render(<Spells raw="" combat={combat} action={action} record={{
    ...records[0],sheet:{...records[0].sheet,level:6},
    progression:{total:6,bonus:3,capacity:{shared:{owners:["pilot","guild"],rank:6,counts:[4,3,3]},independent:{}},
      selection:{pilot:{cantrips:0,prepared:1,ceiling:2,options:[],book}}}
  }}/>);
  fireEvent.click(screen.getByText("Pilot choices · through level 2"));
  fireEvent.click(screen.getByText("Spellbook · Pilot level 3"));
  expect(screen.getByText(/Ask the GM/)).toBeVisible();
  expect(screen.queryByText("Pilot level 2")).toBeNull();
  fireEvent.click(screen.getByText("Savant · Add 2 spells"));
  fireEvent.click(screen.getByText("Level 2 · 1"));
  expect(await screen.findByRole("button",{name:"Gust of Wind"})).toBeVisible();
  expect(action).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Earlier levels"));
  fireEvent.click(await screen.findByText("Pilot level 2"));
  expect(screen.getByText("Study · Add 2 spells")).toBeVisible();
  view.unmount();
});

it.each([false,true])("keeps unprepared book entries out of actions (combat=%s)",async combat=>{
  const action=vi.fn();
  render(<Spells raw="" combat={combat} action={action} record={{
    ...records[0],sheet:{...records[0].sheet,level:1,spell_rosters:{pilot:{
      program:"a".repeat(64),rank:1,cantrips:[],prepared:["a"],collection:["a","b"]}}},
    progression:{total:1,bonus:2,spell_rosters:{pilot:{prepared:["Light"],cantrips:[],unprepared:["Sleep"]}}}
  }}/>);
  fireEvent.click(screen.getByText("Pilot · 1 prepared"));
  expect(screen.getByRole("button",{name:"Light"})).toBeVisible();
  expect(screen.queryByRole("button",{name:"Sleep"})).toBeNull();
  fireEvent.click(screen.getByText("In book · 1 unprepared"));
  expect(await screen.findByRole("button",{name:"Sleep"})).toBeVisible();
  expect(action).not.toHaveBeenCalled();
});

it.each(["current","unknown","changed"])("preserves unprepared observations on swaps and protects stale entries (stale=%s)",async stale=>{
  const {SpellChoices}=await import("./SpellChoices");
  const client=await import("./api");
  const program="1".repeat(64);
  const saved={program:stale==="changed"?"2".repeat(64):program,rank:2,cantrips:[],prepared:["b"],collection:stale==="unknown"?["b","c","gone"]:["b","c"]};
  const sheet={...records[0].sheet,classes:"Pilot 2",level:2,spell_rosters:{pilot:saved}};
  const read=vi.spyOn(client,"api").mockClear().mockResolvedValueOnce(Response.json({program,
    sources:{pilot:{rank:2,cantrips:0,prepared:1,book:true,options:[
      {id:"b",tier:1,label:"Beam"},{id:"c",tier:1,label:"Current"},{id:"d",tier:1,label:"Drift"}
    ]}}}));
  const write=vi.fn();
  render(<SpellChoices world="test" sheet={sheet} set={write} mark={vi.fn()} catalog={data}/>);
  fireEvent.click(screen.getByText(/Spell lists/));
  fireEvent.click(await screen.findByText("Edit Pilot spells"));
  const press=(name:string)=>fireEvent.click(screen.getByText(name));
  const box=(name:RegExp)=>screen.getByLabelText(name,{selector:'input[type="checkbox"]'});
  fireEvent.click(box(/^Beam/));fireEvent.click(box(/^Current/));
  expect(screen.queryByText(/Add .* to book/)).toBeNull();
  if(stale!=="current"){
    expect(screen.getByRole("alert")).toHaveTextContent("recorded book spells are unavailable");
    expect(screen.getByText("Use list")).toBeDisabled();
    press("Cancel");
    expect(write).not.toHaveBeenCalled();
  }else{
    press("Spellbook · 2");
    expect(box(/^Beam/)).toBeChecked();
    expect(box(/^Current/)).toBeDisabled();
    fireEvent.click(box(/^Drift/));
    press("Preparation");
    expect(box(/^Drift/)).not.toBeChecked();
    press("Use list");
    expect(write.mock.calls[0][0].spell_rosters.pilot).toEqual({...saved,prepared:["c"],collection:["b","c","d"]});
  }
  read.mockRestore();
});


it.each([false,true])("keeps feature observations on their own class and revision (combat=%s)",combat=>{
  const record={...records[1],sheet:{...records[1].sheet,
    level:4,classes:"Pilot 3 / Scout 1",feature_choices:{program:"f".repeat(64),picks:{crew:["chart"]}}},
    progression:{total:4,bonus:2,milestones:{
      pilot:{level:3,pending:false,entries:[
        {level:2,title:"Training",repeat:false,choices:["Read charts"],change_after:["watch","night_fall"]},
        {level:3,title:"Advanced",repeat:false,improvements:["Read charts"]}]},
      scout:{level:1,pending:false,entries:[{level:1,title:"Training",repeat:false,choices:null}]}}}};
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  fireEvent.click(screen.getByText("Class progression"));
  expect(screen.getByText("Pilot 3").parentElement).toHaveTextContent("Training — Read charts · change after watch or night fall");
  expect(screen.getByText("Pilot 3").parentElement).toHaveTextContent("Advanced — Read charts");
  expect(screen.getByText("Scout 1").parentElement).toHaveTextContent("Training — choice unrecorded");
  view.rerender(<CharacterSheet pending record={{...record,progression:undefined}} {...props}/>);
  expect(screen.getByText(/Recorded feature choices couldn’t be verified/)).toBeInTheDocument();
  expect(screen.queryByText(/Read charts/)).toBeNull();
});


it("saves only explicit feature choices and separates matching labels by owner",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const program="a".repeat(64);
  const offer=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json([
    {key:"pilot",level:3,options:{},features:[{program,key:"post",rank:2,title:"Duty",count:1,options:{a:"Lookout",b:"Helm"}}]},
    {key:"scout",level:2,options:{},features:[{program,key:"station",rank:1,title:"Duty",count:2,options:{c:"Lookout",d:"Tracks",e:"Charts"}}]}
  ]));
  const write=vi.spyOn(api,"save").mockClear().mockResolvedValueOnce(records[0]);
  const prior={...records[0],sheet:{...records[0].sheet,classes:"Pilot 3 / Scout 2"}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  fireEvent.click(await screen.findByText("Class choices"));
  const [a,c]=await screen.findAllByLabelText("Lookout");
  expect(a).not.toBeChecked();
  expect(c).not.toBeChecked();
  fireEvent.click(a);fireEvent.click(c);
  fireEvent.click(screen.getByLabelText("Helm"));
  expect(a).not.toBeChecked();
  expect(c).toBeChecked();
  fireEvent.click(screen.getByLabelText("Charts"));
  expect(screen.getByLabelText("Tracks")).toBeDisabled();
  fireEvent.click(screen.getByLabelText("Helm"));
  expect(screen.getByLabelText("Helm")).not.toBeChecked();
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(write).toHaveBeenCalledTimes(1));
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  expect(JSON.parse(body.split("\n")[0]).sheet.feature_choices).toEqual({program,picks:{station:["c","e"]}});
  expect(offer).toHaveBeenCalledTimes(1);
  write.mockRestore();offer.mockRestore();
});

it("keeps stale choices out of a new program until cleared without erasing the subclass",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const offer=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json([
    {key:"pilot",level:5,options:{blue:"Blue wing"},features:[{program:"b".repeat(64),key:"post",rank:2,title:"Duty",count:1,options:{a:"Lookout",b:"Helm"}}]}
  ]));
  const prior={...records[0],sheet:{...records[0].sheet,classes:"Pilot 5",subclasses:{pilot:"blue"},
    feature_choices:{program:"a".repeat(64),picks:{post:["a"]}}}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  fireEvent.click(await screen.findByText("Class choices · recorded"));
  fireEvent.click(await screen.findByText("Clear feature choices"));
  expect(screen.getByLabelText("Lookout")).not.toBeChecked();
  expect(screen.getByLabelText("Blue wing")).toBeChecked();
  offer.mockRestore();
});

it("keeps event comparisons hypothetical and reveals them only on the selected branch",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const program="b".repeat(64),previous="a".repeat(64);
  const common={program,rank:2,count:1,branch:"blue",replace:{finish_watch:"watch",finish_voyage:"voyage"}};
  const offer=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json([
    {key:"pilot",level:5,options:{blue:"Blue wing"},features:[
      {program,previous,key:"duty",rank:1,title:"Duty",count:1,options:{a:"Lookout",b:"Helm"}},
      {...common,key:"role",title:"Role",options:{c:"Chart",d:"Steer"}},
      {...common,key:"post",title:"Post",options:{e:"Sail",f:"Guard"}}]}
  ])).mockResolvedValueOnce(Response.json({event:"finish_watch",changed:["post","role"]}));
  const prior={...records[0],sheet:{...records[0].sheet,classes:"Pilot 5",feature_choices:{program:previous,picks:{duty:["a"]}}}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  fireEvent.click(await screen.findByText("Class choices · recorded"));
  fireEvent.click(await screen.findByText("Use current rules in draft"));
  const box=(name:string)=>screen.getByLabelText(name);
  expect(box("Lookout")).toBeChecked();
  expect(screen.queryByLabelText("Chart")).toBeNull();
  fireEvent.click(box("Blue wing"));
  expect(box("Chart")).not.toBeChecked();
  expect(screen.queryByText("Check a swap")).toBeNull();
  fireEvent.click(box("Chart"));
  fireEvent.click(box("Guard"));
  expect(offer).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByText("Check a swap"));
  fireEvent.click(box("Chart → Steer"));
  fireEvent.click(box("Guard → Sail"));
  fireEvent.click(screen.getByText("After watch"));
  expect(await screen.findByText(/Allowed after watch/)).toBeInTheDocument();
  expect(JSON.parse(String(offer.mock.calls[1][2]?.body))).toEqual({
    view:"compare_features",native_world_id:"space",binding_version:1,classes:"Pilot 5",level:5,
    branches:{pilot:"blue"},event:"finish_watch",before:{program,picks:{duty:["a"],role:["c"],post:["f"]}},
    after:{program,picks:{duty:["a"],role:["d"],post:["e"]}}
  });
  expect(box("Chart")).toBeChecked();
  expect(box("Guard")).toBeChecked();
  fireEvent.click(box("Sail"));
  expect(screen.queryByText(/Allowed after watch/)).toBeNull();
  fireEvent.click(box("Blue wing"));
  expect(screen.queryByLabelText("Chart")).toBeNull();
  expect(screen.getByText("Clear feature choices")).toBeInTheDocument();
  fireEvent.click(box("Blue wing"));
  expect(box("Chart")).toBeChecked();
  offer.mockRestore();
});

it.each([false,true])("shows confirmed equipment once on the current revision (combat=%s)",combat=>{
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const training={missing_first:false,pending:[],groups:[
    {kind:"tool",category:"Navigation",items:["Compass","Sextant"],sources:["Pilot (first)","Scout · Pathfinder"]}
  ]};
  const record={...records[1],sheet:{...records[1].sheet,level:3,classes:"Pilot 2 / Scout 1"},
    progression:{total:3,bonus:2,milestones:{},equipment_training:training}};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  fireEvent.click(screen.getByText("Class progression"));
  fireEvent.click(screen.getByText("Equipment training · 2"));
  expect(screen.getByText("Compass, Sextant").parentElement).toHaveTextContent("Pilot (first) · Scout · Pathfinder");
  const unresolved={...record,progression:{...record.progression,equipment_training:{
    missing_first:true,pending:["Scouting"],groups:[]}}};
  view.rerender(<CharacterSheet pending record={unresolved} {...props}/>);
  expect(screen.getByText("Equipment training · Incomplete")).toBeInTheDocument();
  expect(screen.getByText(/Starting class unknown/)).toBeInTheDocument();
  expect(screen.getByText("Scouting · choice unrecorded")).toBeInTheDocument();
  expect(screen.queryByText(/Compass/)).toBeNull();
  view.rerender(<CharacterSheet pending record={{...record,progression:undefined}} {...props}/>);
  expect(screen.queryByText(/Equipment training/)).toBeNull();
});

it.each([false,true])("separates options by grant and clears an old menu (combat=%s)",combat=>{
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const choices={title:"Navigation",limit:2,maximum:1,after:"short_rest",incomplete:false};
  const record={...records[1],sheet:{...records[1].sheet,level:3,classes:"Pilot 2 / Scout 1"},progression:{total:3,bonus:2,milestones:{},equipment_choices:[
    {...choices,track:"pilot",properties:{Course:["Compass","Sextant"]}},
    {...choices,track:"scout",incomplete:true,properties:{Course:["Compass"]}}
  ]}};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  fireEvent.click(screen.getByText("Class progression"));
  const first=screen.getByText("Navigation · Pilot · 2 choices");
  const second=screen.getByText("Navigation · Scout · 2 choices · Incomplete");
  fireEvent.click(first);
  expect(first.parentElement).toHaveTextContent("2 eligible");
  expect(first.parentElement).toHaveTextContent("Replace up to 1 after a short rest.");
  expect(first.parentElement).toHaveTextContent("Course · Compass, Sextant");
  expect(second.parentElement).not.toHaveTextContent("Sextant");
  expect(second.parentElement).toHaveTextContent("Training incomplete");
  view.rerender(<CharacterSheet pending record={{...record,progression:{total:3,bonus:2,milestones:{}}}} {...props}/>);
  expect(screen.queryByText(/Navigation · /)).toBeNull();
});

it("loads equipment on demand and records the same pick for two owners",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const program="a".repeat(64);
  const offer=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json([
    {key:"pilot",level:3,options:{},equipment:true},
    {key:"scout",level:2,options:{},equipment:true},
  ])).mockResolvedValueOnce(Response.json([
    {key:"deck",track:"pilot",program,title:"Tools",limit:1,options:{a:"Compass",b:"Map"}},
    {key:"field",track:"scout",program,title:"Tools",limit:1,options:{a:"Compass",c:"Charts"}},
  ]));
  const write=vi.spyOn(api,"save").mockClear().mockResolvedValueOnce(records[0]);
  const prior={...records[0],sheet:{...records[0].sheet,classes:"Pilot 3 / Scout 2"}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  fireEvent.click(await screen.findByText("Class choices"));
  const toggle=await screen.findByText("Equipment choices");
  expect(offer).toHaveBeenCalledTimes(1);
  fireEvent.click(toggle);
  const [a,c]=await screen.findAllByLabelText("Compass");
  fireEvent.click(a);
  expect(c).not.toBeChecked();
  expect(screen.getByLabelText("Map")).toBeDisabled();
  fireEvent.click(c);
  const search=screen.getByLabelText("Filter equipment");
  fireEvent.change(search,{target:{value:"chart"}});
  expect(fireEvent.keyDown(search,{key:"Enter",cancelable:true})).toBe(false);
  expect(write).not.toHaveBeenCalled();
  expect(screen.getAllByLabelText("Compass")).toHaveLength(2);
  expect(screen.queryByLabelText("Map")).toBeNull();
  fireEvent.click(screen.getByText("Save new version"));
  await waitFor(()=>expect(write).toHaveBeenCalledTimes(1));
  const body=await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;
    reader.readAsText(write.mock.calls[0][1]);
  });
  expect(JSON.parse(body.split("\n")[0]).sheet.equipment_choices).toEqual({program,picks:{deck:["a"],field:["a"]}});
  expect(offer).toHaveBeenCalledTimes(2);
  write.mockRestore();offer.mockRestore();
});

it("recognizes restored equipment training independently of entry and pick order",async()=>{
  const {equipmentContext}=await import("./SheetReview");
  const prior={...records[0].sheet,subclasses:{pilot:"air",sailor:"sea"},
    feature_choices:{program:"p",picks:{nav:["b","a"],tech:["c"]}}};
  const restored={...prior,subclasses:{sailor:"sea",pilot:"air"},
    feature_choices:{program:"p",picks:{tech:["c"],nav:["a","b"]}}};
  expect(equipmentContext(restored)).toBe(equipmentContext(prior));
  expect(prior.feature_choices.picks.nav).toEqual(["b","a"]);
  restored.subclasses.pilot="ground";
  expect(equipmentContext(restored)).not.toBe(equipmentContext(prior));
  restored.subclasses.pilot="air";
  restored.feature_choices.picks.nav=["a","c"];
  expect(equipmentContext(restored)).not.toBe(equipmentContext(prior));
});

it("checks equipment exchanges from a saved source without saving the sheet or a rest",async()=>{
  const api=await import("./api");
  const {SheetReview}=await import("./SheetReview");
  Object.assign(HTMLDialogElement.prototype,{showModal:vi.fn(),close:vi.fn()});
  vi.mocked(api.original).mockResolvedValueOnce(Object.assign(new File(["%PDF-test"],"sheet.pdf"),{arrayBuffer:async()=>new ArrayBuffer(9)}));
  const program="a".repeat(64);
  const offer=vi.spyOn(api,"api").mockClear().mockResolvedValueOnce(Response.json([
    {key:"pilot",level:3,options:{},equipment:true},
  ])).mockResolvedValueOnce(Response.json([
    {key:"deck",track:"pilot",program,title:"Tools",limit:1,options:{a:"Compass",b:"Map"},
      event:"finish_watch",after:"night_watch",maximum:1}
  ])).mockResolvedValueOnce(Response.json({event:"finish_watch",changed:["deck"]}));
  const write=vi.spyOn(api,"save").mockClear();
  const before={program,picks:{deck:["a"]}};
  const prior={...records[0],sheet:{...records[0].sheet,classes:"Pilot 3",level:3,equipment_choices:before}};
  render(<SheetReview mode="correct" world="test" catalog={data} prior={prior} close={vi.fn()} done={vi.fn()}/>);
  fireEvent.click(await screen.findByText("Class choices · recorded"));
  fireEvent.click(await screen.findByText("Equipment choices · recorded"));
  fireEvent.click(await screen.findByLabelText("Compass"));
  expect(screen.queryByText("Check swap after night watch")).toBeNull();
  fireEvent.click(screen.getByLabelText("Map"));
  fireEvent.click(screen.getByText("Check swap after night watch"));
  await screen.findByText("Allowed after night watch. No rest recorded.");
  const options=offer.mock.calls[2][2];
  expect(JSON.parse(String(options?.body))).toMatchObject({
    view:"compare_equipment",event:"finish_watch",before,after:{program,picks:{deck:["b"]}}
  });
  fireEvent.click(screen.getByLabelText("Map"));
  expect(screen.queryByText("Allowed after night watch. No rest recorded.")).toBeNull();
  expect(write).not.toHaveBeenCalled();
  write.mockRestore();offer.mockRestore();
});

it.each([false,true])("keeps overlapping checks separate on the selected sheet (combat=%s)",combat=>{
  const choice=(label:string)=>({ceiling:1,cantrips:3,prepared:4,options:[],benefits:[{label,group:"path",option:"reader",amount:1,
    check:{axis:"intelligence",modifier:"wisdom",minimum:1,skills:["skill_arcana"],bonus:3}}]});
  const record={...records[1],sheet:{...records[1].sheet,level:2},
    progression:{total:2,bonus:2,selection:{pilot:choice("Reader"),scout:choice("Scholar")}}};
  const props={world:"test",catalog:data,combatSpells:combat?()=>null:undefined};
  const view=render(<CharacterSheet pending record={record} {...props}/>);
  fireEvent.click(screen.getByText("Saving throws & skills"));
  expect(screen.getAllByText(/\+3 on INT checks \(arcana\)/)).toHaveLength(2);
  expect(screen.getByText(/Overlapping bonuses/)).toBeVisible();
  view.rerender(<CharacterSheet pending record={records[1]} {...props}/>);
  expect(screen.queryByText(/Overlapping bonuses/)).toBeNull();
});

it("requests the selected owner's extra cantrip without recording it",async()=>{
  const {SpellChoices}=await import("./SpellChoices");
  const client=await import("./api");
  const program="1".repeat(64);
  const sheet={...records[0].sheet,classes:"Pilot 2",level:2,feature_choices:{program,picks:{path:["reader"]}}};
  const read=vi.spyOn(client,"api").mockClear().mockResolvedValueOnce(Response.json({program,
    sources:{pilot:{rank:2,cantrips:3,prepared:1,book:false,benefits:[{label:"Reader",amount:1}],options:[]}}}));
  const write=vi.fn();
  render(<SpellChoices world="test" sheet={sheet} set={write} mark={vi.fn()} catalog={data}/>);
  fireEvent.click(screen.getByText(/Spell lists/));
  fireEvent.click(await screen.findByText("Choose Pilot spells"));
  expect(JSON.parse(String(read.mock.calls[0][2]?.body)).feature_choices).toEqual(sheet.feature_choices);
  expect(screen.getByText("Reader · +1 cantrip included")).toBeVisible();
  expect(screen.getByText(/Cantrips 0\/3/)).toBeVisible();
  expect(write).not.toHaveBeenCalled();
});

it("skips a base-only swap check after trimming a previously expanded list",async()=>{
  const {SpellChoices}=await import("./SpellChoices");
  const client=await import("./api");
  const program="1".repeat(64);
  const prior={program,rank:2,cantrips:["a","b"],prepared:["c"]};
  const sheet={...records[0].sheet,classes:"Pilot 2",level:2,spell_rosters:{pilot:{...prior,cantrips:["a"]}}};
  vi.spyOn(client,"api").mockClear().mockResolvedValueOnce(Response.json({program,
    sources:{pilot:{rank:2,cantrips:1,prepared:1,book:false,options:[],change:{event:"refresh",limit:"all"}}}}));
  render(<SpellChoices world="test" sheet={sheet} set={vi.fn()} mark={vi.fn()} catalog={data}
    priorRecord={{...records[0],sheet:{...sheet,spell_rosters:{pilot:prior},
      feature_choices:{program,picks:{path:["reader"]}}}}}/>);
  fireEvent.click(screen.getByText(/Spell lists/));
  await screen.findByText("Edit Pilot spells");
  expect(screen.queryByText("Check Long Rest")).toBeNull();
});

it("checks only a verified retained grant and sends only the local choices",async()=>{
  const {SpellChoices}=await import("./SpellChoices");
  const client=await import("./api");
  const program="1".repeat(64);
  const features={program,picks:{path:["reader"],other:["scout"]}};
  const before={program,rank:1,cantrips:["a","b"],prepared:["c"]};
  const after={...before,rank:2,cantrips:["a","d","e"]};
  const sheet={...records[0].sheet,classes:"Pilot 2",level:2,feature_choices:features,spell_rosters:{pilot:after}};
  const source={ceiling:1,prepared:1,cantrips:2,options:[],benefits:[{
    group:"path",option:"reader",label:"Reader",amount:1,
    check:{axis:"wit",modifier:"bonus",minimum:1,skills:["Lore"],bonus:2}}]};
  const previous="2".repeat(64);
  const saved={...records[0],sheet:{...sheet,level:1,classes:"Pilot 1",spell_rosters:{pilot:before},
    feature_choices:{...features,program:previous}},
    progression:{total:1,bonus:2,selection:{pilot:source},milestones:{pilot:{level:1,pending:false,entries:[]}}}};
  const read=vi.spyOn(client,"api").mockClear()
    .mockResolvedValueOnce(Response.json({program,sources:{pilot:{...source,rank:2,cantrips:3,book:false}}}))
    .mockResolvedValueOnce(Response.json({prepared:{within_limit:true,removed:0,allowance:0,growth:0},
      cantrips:{within_limit:true,removed:1,allowance:1,growth:1}}));
  const show=(priorRecord:Catalog["sheets"][number])=><SpellChoices world="test" sheet={sheet} set={vi.fn()}
    mark={vi.fn()} catalog={data} priorRecord={priorRecord}/>;
  const view=render(show(saved));
  fireEvent.click(screen.getByText(/Spell lists/));
  const label="Check Pilot level gain";
  await screen.findByText(label);
  for(const invalid of [
    {...saved,progression:{...saved.progression,benefits_unverified:true}},
    {...saved,progression:{...saved.progression,total:2}},
    {...saved,sheet:{...saved.sheet,feature_choices:{program,picks:{path:["other"]}}}},
    {...saved,sheet:{...saved.sheet,spell_rosters:{pilot:{...before,cantrips:["a"]}}}},
  ]){
    view.rerender(show(invalid));
    expect(screen.queryByText(label)).toBeNull();
  }
  view.rerender(show(saved));
  fireEvent.click(screen.getByText(label));
  expect(await screen.findByText("Cantrips · 1 replaced, 1 allowed · 1 new")).toBeVisible();
  const local={program,picks:{path:["reader"]}};
  expect(JSON.parse(String(read.mock.calls[1][2]?.body)).retained).toEqual({before:{...local,program:previous},after:local});
});
