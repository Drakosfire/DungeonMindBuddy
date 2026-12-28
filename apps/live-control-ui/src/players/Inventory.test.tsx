import {fireEvent,render,screen,waitFor} from "@testing-library/react";
import {it,expect,vi} from "vitest";
import {Inventory} from "./Inventory";
import {api} from "./api";
import type {Snapshot} from "./api";
vi.mock("./api",()=>({api:vi.fn(),message:(e:Error)=>e.message}));
const props={world:"test",catalog:{native_world_id:"space",binding_version:1},record:{pc_id:"pc",revision:3,sheet:{inventory:"Rope"}} as Snapshot};
const item={key:"graph:a",name:"Gem",state:"possessed",available:true,history:[{session:7,from_name:"Scout",relation:"possesses",to_name:"Gem",assertion:"a",refs:["s"]}],reviews:[]};
const view={can_review:true,campaign:"a",campaigns:["a"],graph_revision:"r",expected:0,items:[item]};
const json=(body:unknown)=>new Response(JSON.stringify(body));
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
  fireEvent.click(screen.getByText("Load World"));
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
  fireEvent.change(await screen.findByLabelText("Through session"),{target:{value:"8"}});
  fireEvent.click(screen.getByText("Show"));
  await screen.findByText(/Through session 8/);
  fireEvent.change(screen.getByLabelText("Campaign"),{target:{value:"b"}});
  await screen.findByText("Unavailable");
  fireEvent.click(screen.getByText("Load World"));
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
  expect(screen.getByLabelText("Radius in feet")).toHaveValue(null);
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
  fireEvent.click(screen.getByText("Refresh"));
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
