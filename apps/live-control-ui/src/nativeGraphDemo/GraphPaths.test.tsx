import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { GraphPaths } from "./GraphPaths";
import type { NativeGraph } from "./nativeGraphDemoApi";
import type { Paths } from "./graphPaths";

afterEach(cleanup);

it("follows reviewed roles without merging an unrelated namesake and inspects the source claim",async()=>{
  const graph = {nodes:["First","Second","Third","Ari","Ari","Ari","silver charm","The guard intervened.","Monster","Traveler","Rowan","Rowan"].map((name,i)=>({id:String(i),name,kind:"object"}))} as unknown as NativeGraph;
  const paths: Paths = { groups:[["3","4"]],related:[["5","4"],["10","11"]],claims:["makes","offers","takes"].map((predicate,i)=>({
    id:String(i),predicate,standing:"reported",kind:"event",session:3-i,category:null,
    uncertainty:null,modality:i===1?"proposed":"completed",roles:[ [String(i+3),"actor",0],...(i===0?[["6","target",0] as const]:[])],
  }))};
  paths.claims.push({id:"7",kind:"link",predicate:"attacked before the guard killed",
    roles:[["8","actor",0],["9","target",0]],session:8,category:null,
    standing:"reported",modality:"rescue",uncertainty:null});
  paths.claims[2].roles.push(["10","target",0]);
  paths.claims[1].roles.push(["11","target",0]);
  paths.claims[0].uncertainty="?";
  paths.claims[0].semantic={rule:"completed_making",edges:[["3","makes","6"]],facets:[["6","item"]]};
  paths.claims[1].reviewed_facets=[["4","character"]];
  paths.claims[2].reviewed=[["Kit","later_title","the Warden"]];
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
    const filter = dialog.getByLabelText("Connection type");
    fireEvent.change(filter,{target:{value:"character"}});
    expect(dialog.getByRole("article")).toHaveTextContent("Reviewed character");
    expect(dialog.getByRole("article")).toHaveTextContent("offers");
    fireEvent.change(filter,{target:{value:"shared"}});
    expect(dialog.getByRole("article")).toHaveTextContent("Identity unconfirmed");
    expect(dialog.getAllByRole("button",{name:/View related claim/})).toHaveLength(1);
    fireEvent.click(dialog.getByRole("button",{name:/View related claim · Ari, Rowan · Session 2/}));
    expect(dialog.getByRole("article")).toHaveTextContent("offers");
    fireEvent.click(dialog.getByText(/Clear focus/));
    fireEvent.change(filter,{target:{value:"reviewed"}});
    fireEvent.change(dialog.getByRole("searchbox"),{target:{value:"Kit later known as the Warden"}});
    expect(dialog.getByRole("article")).toHaveTextContent("Reviewed in this account");
    expect(dialog.getByText("later known as →")).toBeVisible();
    expect(dialog.queryByRole("button",{name:"the Warden"})).toBeNull();
    fireEvent.change(filter,{target:{value:""}});
    fireEvent.change(await dialog.findByRole("searchbox"),{target:{value:"makes silver charm"}});
    expect(dialog.getByText("Item")).toBeVisible();
    expect(dialog.getByText("makes →")).toBeVisible();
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

it("rejects derived pointers outside the claim and wrong role direction",async()=>{
  const {validatePaths} = await import("./graphPaths");
  const graph = {nodes:["c","a","b","x"].map(id=>({id})),
    edges:["a","b"].map(target_id=>({source_id:"c",target_id}))} as unknown as NativeGraph;
  const claim = {id:"c",kind:"event",session:1,standing:"observed",modality:"completed",
    category:null,uncertainty:"?",predicate:"makes",roles:[["a","actor",0],["b","target",0]]};
  const test = (edge:string[], item:string) => validatePaths({groups:[],related:[],claims:[{...claim,
    semantic:{rule:"completed_making",edges:[edge],facets:[[item,"item"]]}}]},graph);
  expect(test(["a","makes","b"],"b")).not.toBeNull();
  expect(test(["a","makes","x"],"b")).toBeNull();
  expect(test(["a","makes","b"],"a")).toBeNull();
  expect(test(["b","makes","a"],"a")).toBeNull();
  expect(test(["a","owns","b"],"b")).toBeNull();
});

it("restricts a source category to its first reference role",async()=>{
  const {validatePaths} = await import("./graphPaths");
  const graph = {nodes:["c","a","b"].map(id=>({id})),
    edges:["a","b"].map(target_id=>({source_id:"c",target_id}))} as unknown as NativeGraph;
  const read = (subject:string,facet:string)=>validatePaths({groups:[],related:[],partial_facets:true,
    claims:[{id:"c",kind:"reference",category:"person",session:null,standing:null,modality:null,
      uncertainty:null,predicate:null,roles:[["a","about",0],["b","about",1]],subject_facet:[subject,facet]}]},graph);
  expect(read("a","character")?.partial_facets).toBe(true);
  expect(read("b","character")).toBeNull();
  expect(read("a","location")).toBeNull();
});

it("scopes chronology to current claims and opens an ordered action group",async()=>{
  const {validNarrative}=await import("./graphPaths");
  const {Story}=await import("./Story");
  const graph={nodes:["A door opens","Two charges","The guard retreats","Rider"].map((name,i)=>({id:String(i),name}))} as NativeGraph;
  const claims:Paths["claims"]=["0","1","2"].map(id=>({id,session:8,kind:"event",roles:[["3","actor",0]],
    standing:"reported",predicate:"moves",modality:"completed",category:null,uncertainty:null}));
  const segment={id:"x",members:["0","1","2"],actions:["1","2"],activity:"combat",activities:[],highlights:[],reason:"combat cues"};
  const session={campaign:"north-c1",session:8,source:"source",links:[],segments:[segment],
    positions:Object.fromEntries(claims.map((c,index)=>[c.id,{line:9,scene:index===1?"Gate":"Courtyard",order:"first",index}]))};
  const narrative={sessions:[session],unplaced:0};
  expect(validNarrative(narrative,claims)).toBe(true);
  expect(validNarrative({...narrative,sessions:[session,session]},claims)).toBe(false);
  expect(validNarrative({sessions:[{...session,segments:[{...segment,actions:["3"]}]}],unplaced:0},claims)).toBe(false);
  const inspect=vi.fn();
  render(<Story graph={graph} initial={null} paths={{claims,groups:[],related:[],narrative}} inspect={inspect}/>);
  expect(screen.getByText(/Last in group/).closest("summary")).toHaveTextContent("The guard retreats");
  fireEvent.change(screen.getByLabelText("Filter scene labels"),{target:{value:"court"}});
  fireEvent.change(screen.getByLabelText("Find events and participants"),{target:{value:"charges"}});
  fireEvent.click(screen.getByText("Courtyard / Gate"));
  fireEvent.click(screen.getByText("Attacks and attempts · 2"));
  expect(screen.getByText("Two charges")).toBeVisible();
  fireEvent.click(screen.getAllByText("Inspect claim ↗")[1]);
  expect(inspect).toHaveBeenCalledWith("1");
  fireEvent.change(screen.getByLabelText("Filter scene labels"),{target:{value:"elsewhere"}});
  expect(screen.getByText(/No matching recap/)).toBeVisible();
});

it("replays scoped scene operations without adding members and holds stale operations",async()=>{
  const {replay}=await import("./storyEdits");
  const input={id:"a",members:["a","b","c"],actions:["b"],highlights:["a"],activity:"combat",activities:[],reason:"automatic"};
  const split={kind:"split",id:"a",before:"b"} as const;
  const [left,right]=replay([input],[split]).sections;
  expect(left.members).toEqual(["a"]);
  expect(right.actions).toEqual(["b"]);
  expect(right.highlights).toEqual([]);
  const edit={kind:"label",id:right.id,title:"Skirmish",activity:"confrontation"} as const;
  const changed=replay([input],[split,edit]);
  expect(changed.sections[1].title).toBe("Skirmish");
  const merged=replay([input],[split,edit,{kind:"join",id:left.id,next:right.id}]);
  expect(merged.sections[0].members).toEqual(input.members);
  const replaced={...input,id:"new",members:["b","c"]};
  expect(replay([replaced],[split,edit])).toEqual({held:2,sections:[replaced]});
});

it("shows both witnesses and limits possible continuations to linked adjacent combats",async()=>{
  const {Story}=await import("./Story");
  const graph={nodes:["First","Second","Third","History","Fourth"].map((name,i)=>({id:String(i),name}))} as NativeGraph;
  const claims:Paths["claims"]=graph.nodes.map(({id})=>({id,session:Number(id)<2?1:2,kind:id==="3"?"link":"event",roles:[],
    standing:"reported",predicate:"moves",modality:"completed",category:null,uncertainty:null}));
  const sessions=[1,2].map(session=>{
    const members=session===1?["0","1"]:["2","4"];
    return {campaign:"north-c1",session,source:String(session),
      links:session===1?[]:[{id:"3",now:["4","2"],earlier:["0","1","0"]}],
      segments:[{id:String(session),members,actions:[],activity:"combat",activities:[],highlights:[],reason:"combat cues"}],
      positions:Object.fromEntries([...members,...(session===2?["3"]:[])].map((id,index)=>[id,{line:1,scene:"Hall",order:"",index}]))};
  });
  render(<Story graph={graph} initial={null} paths={{claims,groups:[],related:[],narrative:{sessions,unplaced:0}}} inspect={vi.fn()}/>);
  fireEvent.click(screen.getByText(/Earlier evidence/));
  expect(screen.queryByText("First ↗")).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:/Session 1 · 2 events/}));
  const witnesses=screen.getAllByRole("button",{name:/^(First|Second) ↗/});
  expect(witnesses.map(b=>b.textContent)).toEqual(["First ↗","Second ↗"]);
  fireEvent.click(witnesses[1]);
  expect(screen.getByText(/Possible continuation · Session 2/)).toBeVisible();
  fireEvent.click(screen.getByText(/Possible continuation · Session 2/));
  expect(document.querySelector(".story-destination")).toHaveTextContent("Third");
  fireEvent.click(screen.getByText(/Possible continuation · Session 1 · last event in group/));
  expect(document.querySelector(".story-destination")).toHaveTextContent("Second");
  expect(document.querySelector(".story-destination")).not.toHaveTextContent("First");
});

it("keeps alternatives and decisions visible and opens other evidence without expanding attacks",async()=>{
  const {Story}=await import("./Story");
  const graph={nodes:["Two routes remain possible","A scout warns of danger","They plan to wait"].map((name,i)=>({id:String(i),name}))} as NativeGraph;
  const claims:Paths["claims"]=["alternatives","warning","plan"].map((modality,i)=>({id:String(i),session:1,kind:"event",roles:[],
    standing:"reported",predicate:"says",modality,category:null,uncertainty:null}));
  const members=claims.map(c=>c.id);
  const sessions=[{campaign:"east-c1",session:1,source:"s",links:[],
    segments:[{id:"x",members,actions:[],activity:"planning",activities:[],highlights:members,reason:"shared passage"}],
    positions:Object.fromEntries(members.map((id,index)=>[id,{line:1,scene:"Road",order:"",index}]))}];
  const inspect=vi.fn();
  render(<Story graph={graph} initial={null} paths={{claims,groups:[],related:[],narrative:{sessions,unplaced:0}}} inspect={inspect}/>);
  expect(screen.queryByText(/Last in group/)).toBeNull();
  for(const text of ["Two routes remain possible","They plan to wait"]){
    expect(screen.getAllByText(text).some(node=>node.closest("summary"))).toBe(true);
  }
  fireEvent.click(screen.getByText("Inspect 1 highlight · warning"));
  fireEvent.click(screen.getByRole("button",{name:"Inspect evidence ↗"}));
  expect(inspect).toHaveBeenCalledWith("1");
});

it("wraps only contiguous unchanged passages and exposes the individual scenes on search",async()=>{
  const {Story}=await import("./Story");
  const {validNarrative}=await import("./graphPaths");
  const graph={nodes:["An offer","A counteroffer","They agree"].map((name,i)=>({id:String(i),name}))} as NativeGraph;
  const claims:Paths["claims"]=graph.nodes.map(({id})=>({id,session:1,kind:"event",roles:[],
    standing:"reported",predicate:"says",modality:"reported",category:null,uncertainty:null}));
  const members=claims.map(c=>c.id);
  const chapter={campaign:"east-c1",session:1,source:"s",links:[],
    segments:members.map(id=>({id,members:[id],actions:[],activity:"scene",activities:[],highlights:[],reason:"shared passage"})),
    positions:Object.fromEntries(members.map((id,index)=>[id,{line:index+1,scene:"Hall",order:"",index,development:index===1?"unresolved" as const:undefined}]))};
  const data=(children:string[])=>({sessions:[{...chapter,series:[{id:"series",children,label:"Hall"}]}],unplaced:0});
  expect(validNarrative(data(["0","2","1"]),claims)).toBe(false);
  expect(validNarrative(data(["0","1","1"]),claims)).toBe(false);
  const narrative=data(members);
  expect(validNarrative(narrative,claims)).toBe(true);
  render(<Story graph={graph} initial={null} paths={{claims,groups:[],related:[],narrative}} inspect={vi.fn()}/>);
  expect(screen.getByText(/1 group · 3 events/)).toBeVisible();
  fireEvent.click(screen.getByText("Developments · 1 cue"));
  fireEvent.click(screen.getByText("Marked unresolved · 1"));
  expect(screen.getByText("Open scene · Hall")).toBeVisible();
  fireEvent.click(screen.getByText("Related passages"));
  expect(screen.getByText(/Consecutive entries/)).toBeVisible();
  fireEvent.change(screen.getByLabelText("Find events and participants"),{target:{value:"counteroffer"}});
  expect(screen.queryByText("Related passages")).toBeNull();
  expect(screen.getByText(/1 group · 1 event/)).toBeVisible();
});

it("only suggests repeated alternating actor labels and excludes targets",async()=>{
  const {SceneTracks,alternating}=await import("./SceneTracks");
  const row=(...names:string[])=>new Map(names.map(n=>[n,[n]]));
  expect(alternating([row("a"),row("a","b"),row("a"),row("b")])).toBeUndefined();
  const members=["0","1","2","3"];
  const chapter={campaign:"east-c1",session:1,source:"s",links:[],
    segments:members.map(id=>({id,members:[id],actions:[],activity:"scene",activities:[],highlights:[],reason:"shared passage"})),
    positions:Object.fromEntries(members.map((id,index)=>[id,{line:index+1,scene:"Hall",order:id,index}]))};
  const claims:Paths["claims"]=members.map((id,i)=>({id,kind:"event",session:1,standing:"reported",
    modality:"attempt",predicate:"tries",category:null,uncertainty:null,roles:[[i%2?"b":"a","actor",0],["x","target",0]]}));
  const go=vi.fn();
  render(<SceneTracks chapter={chapter} sections={chapter.segments} names={new Map([["a","A"],["b","B"],["x","X"]])}
    claims={new Map(claims.map(c=>[c.id,c]))} go={go}/>);
  fireEvent.click(screen.getByText("Compare actors · alternating scenes"));
  expect(await screen.findByLabelText("Actor 1")).toHaveValue("A");
  expect(screen.queryByText("X")).toBeNull();
  fireEvent.click(screen.getByText("tries · 2"));
  expect(go).toHaveBeenCalledWith("2");
});

it("prioritizes exact directory labels and links grouped references to event appearances without fusing namesakes",async()=>{
  const {WorldDirectory}=await import("./WorldDirectory");
  const graph={nodes:["Guide","Arrives","Leaves","Ari","Ari","Ari","An Ari rumor","Tells"].map((name,i)=>({id:String(i),name}))} as NativeGraph;
  const claims:Paths["claims"]=["3","4","5","6"].map((id,i)=>({
    id:i===3?"7":String(i),kind:i?"event":"reference",category:null,predicate:"mentions",
    modality:"reported",uncertainty:null,standing:"reported",session:i?1:null,roles:[[id,i?"actor":"about",0]]}));
  claims[0].subject_facet=["3","character"];
  const paths:Paths={claims,groups:[["3","4"]],related:[],narrative:{unplaced:0,sessions:[{
    session:1,source:"s",campaign:"c",links:[],positions:{},segments:[{
      id:"s",activity:"scene",activities:[],members:["1","2","7"],actions:[],highlights:[],reason:"group"}]
  }]}};
  const follow=vi.fn();
  render(<WorldDirectory graph={graph} paths={paths} follow={follow}/>);
  fireEvent.change(screen.getByLabelText("Search directory"),{target:{value:"ari"}});
  expect(screen.getAllByRole("article")).toHaveLength(3);
  expect(screen.getAllByRole("article")[1]).toHaveTextContent("Leaves");
  fireEvent.click(screen.getAllByText("Compare “Ari” (2)")[0]);
  expect(screen.getAllByRole("article")).toHaveLength(2);
  expect(screen.queryByText("An Ari rumor")).toBeNull();
  expect(screen.getAllByRole("article")[0]).toHaveTextContent("Worldbuilding");
  fireEvent.change(screen.getByLabelText("Directory type"),{target:{value:"character"}});
  fireEvent.click(screen.getByText("Sessions (1)"));
  expect(follow).toHaveBeenCalledWith("4",true);
  fireEvent.click(screen.getByText("Connections (2)"));
  expect(follow).toHaveBeenCalledWith("3",false);
  cleanup();
  claims.push({...claims[1],id:"8",kind:"link",roles:[["9","actor",0]],session:2});
  paths.groups[0].push("9");
  paths.narrative!.sessions.push({campaign:"north-c2",session:2,source:"t",segments:[],positions:{},links:[{id:"8",now:[],earlier:[]}]});
  const extended={...graph,nodes:[...graph.nodes,{id:"8",name:"Earlier history"},{id:"9",name:"Alias"}]} as NativeGraph;
  render(<WorldDirectory graph={extended} paths={paths} initial="9" follow={follow}/>);
  expect(screen.getByLabelText("Search directory")).toHaveValue("Ari");
  expect(screen.getAllByRole("article")).toHaveLength(2);
  expect(screen.getAllByRole("article")[0]).toHaveTextContent("Campaign 2");
  expect(screen.getByText("Sessions (2)")).toBeVisible();
  fireEvent.click(screen.getByText("All names"));
  expect(screen.getAllByRole("article")).toHaveLength(3);
});

it("replays edits on restored evidence using only current IDs and holds changed or ambiguous evidence",async()=>{
  const {protect,replay}=await import("./storyEdits");
  const a={id:"a",editKey:"one",members:["a","b"],actions:["b"],highlights:["a"],activity:"combat",activities:[],reason:"automatic"};
  const b={...a,id:"c",editKey:"two",members:["c"],actions:[],highlights:[]};
  const history=protect([a,b],[
    {kind:"split",id:"a",before:"b"},
    {kind:"label",id:"a/R/1",title:"Escape",activity:"travel"},
    {kind:"join",id:"a/R/1",next:"c"},
  ]);
  const x={...a,id:"x",members:["x","y"],actions:["y"],highlights:["x"]};
  const z={...b,id:"z",members:["z"]};
  const result=replay([x,z],history);
  expect(result.held).toBe(0);
  expect(result.sections.map(s=>s.members)).toEqual([["x"],["y","z"]]);
  expect(result.sections[1]).toMatchObject({title:"Escape",actions:["y"]});
  expect(replay([a,x,z],history).held).toBe(3);
  expect(replay([{...a,editKey:"changed"},b],history).held).toBe(3);
  expect(replay([x,{...z,editKey:"changed"}],history).held).toBe(1);
  expect(protect([x,z],[{kind:"split",id:"a",before:"b"}])[0].anchor).toBeUndefined();
});

it("pages through unflagged events with attribution, uncertainty and direct evidence",async()=>{
  const {EventReader}=await import("./EventReader");
  const members=Array.from({length:13},(_,i)=>String(i));
  const claims:Paths["claims"]=members.map(id=>({id,kind:"event",roles:[["r","reporter",0]],
    session:1,standing:"reported",modality:"plan",predicate:"travel",uncertainty:"unconfirmed",category:null}));
  const sections=[{id:"s",members,actions:[],highlights:[],activity:"planning",activities:[],reason:"test"}];
  const chapter={campaign:"c",session:1,source:"d",links:[],segments:sections,
    positions:Object.fromEntries(members.map((id,index)=>[id,{line:1,scene:"Road",order:"",index}]))};
  const inspect=vi.fn(),go=vi.fn();
  render(<EventReader chapter={chapter} sections={sections} claims={new Map(claims.map(c=>[c.id,c]))}
    names={new Map([["r","Ari"],["12","They may leave"]])} go={go} inspect={inspect}/>);
  expect(screen.queryAllByRole("listitem")).toHaveLength(0);
  fireEvent.click(screen.getByText("Read events · 13"));
  expect(await screen.findAllByRole("listitem")).toHaveLength(12);
  fireEvent.click(screen.getByText("Next events"));
  expect(screen.getByRole("listitem").textContent).toContain("reported · plan · unconfirmed");
  expect(screen.getByText("travel / reporter · Ari")).toBeTruthy();
  fireEvent.click(screen.getByText("Inspect evidence ↗"));
  expect(inspect).toHaveBeenCalledWith("12");
  fireEvent.click(screen.getByText("Show in scene"));
  expect(go).toHaveBeenCalledWith("12");
  fireEvent.click(screen.getByText("Previous events"));
  expect(screen.queryByText("They may leave")).toBeNull();
});

it("finds matching scene labels without claiming a role or merging names",async()=>{
  const {WorldDirectory}=await import("./WorldDirectory");
  const {Story}=await import("./Story");
  const graph={nodes:["Enter","Wait","Leave"].map((name,i)=>({name,id:String(i)}))} as NativeGraph;
  const claims:Paths["claims"]=graph.nodes.map(({id})=>({id,session:1,kind:"event",roles:[],
    standing:"observed",predicate:"moves",modality:"observed",category:null,uncertainty:null}));
  const positions=Object.fromEntries(["Old port","Quay","Hill"].map((scene,index)=>[String(index),{scene,index,line:1,order:""}]));
  const segments=[["0","1"],["2"]].map(members=>({id:members[0],members,actions:[],activity:"travel",activities:[],highlights:[],reason:"passage"}));
  const paths:Paths={claims,groups:[],related:[],narrative:{unplaced:0,sessions:[
    {campaign:"c",source:"s",session:1,positions,segments,links:[]}
  ]}};
  const findScenes=vi.fn(),follow=vi.fn();
  const dir=render(<WorldDirectory graph={graph} paths={paths} follow={follow} findScenes={findScenes}/>);
  fireEvent.change(screen.getByLabelText("Search directory"),{target:{value:"  PORT "}});
  fireEvent.click(screen.getByText("Search scene labels · 1 session"));
  expect(findScenes).toHaveBeenCalledWith("PORT");
  expect(follow).not.toHaveBeenCalled();
  dir.unmount();
  render(<Story graph={graph} paths={paths} initial={null} initialPlace="PORT" inspect={vi.fn()}/>);
  expect(screen.getByText(/Scene label matches with context/)).toHaveTextContent("2 events");
  expect(screen.queryByText("Hill")).toBeNull();
  fireEvent.click(screen.getByText("Clear"));
  expect(screen.getByText(/Suggested scenes/)).toHaveTextContent("3 events");
});

it("marks shared graph roles without treating equal text as identity",async()=>{
  const {EarlierEvents}=await import("./EarlierEvents");
  const chapter={campaign:"west",session:1,source:"d",segments:[],links:[],
    positions:Object.fromEntries(["a","b"].map((id,index)=>[id,{index,scene:"Gate",order:"",line:null}]))};
  const claims:Paths["claims"]=["a","b","l"].map(id=>({id,session:id==="l"?2:1,kind:id==="l"?"link":"event",
    standing:"reported",modality:"account",predicate:"heard",category:null,uncertainty:"unclear",roles:[[id+"r","target",0]]}));
  render(<EarlierEvents link={{id:"l",earlier:["a","b"],now:[]}} claims={new Map(claims.map(c=>[c.id,c]))}
    names={new Map([["a","First"],["b","Second"],["ar","Ash"],["br","Ash"],["lr","Ash"]])}
    where={new Map([["a",chapter],["b",chapter]])} group={id=>id==="ar"?"lr":id} go={vi.fn()}/>);
  fireEvent.click(screen.getByRole("button"));
  const rows=screen.getAllByRole("listitem");
  expect(rows[0]).toHaveTextContent("Also on the link · target · Ash");
  expect(rows[1]).not.toHaveTextContent("Also on the link");
  expect(rows[1]).toHaveTextContent("unclear");
  const find=screen.getByRole("searchbox",{name:"Find in Session 1"});
  fireEvent.change(find,{target:{value:"  sEcOnD "}});
  expect(screen.getByRole("status")).toHaveTextContent("1 of 2");
  expect(screen.getByRole("listitem")).toHaveTextContent("unclear");
  expect(screen.getByRole("listitem")).not.toHaveTextContent("Also on the link");
  fireEvent.change(find,{target:{value:"Ash"}});
  expect(screen.getAllByRole("listitem")[1]).toHaveTextContent("Matching names · target · Ash");
  fireEvent.change(find,{target:{value:"miss"}});
  expect(screen.getByRole("status")).toHaveTextContent("0 of 2");
  fireEvent.click(screen.getByRole("button"));
  fireEvent.click(screen.getByRole("button"));
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
});

it("lets the reader retry interrupted paths in place and stops on denial or a mismatched catalogue",async()=>{
  const {NativeGraphDemoApiError}=await import("./nativeGraphDemoApi");
  const graph={nodes:[],edges:[],world_id:"a",revision_id:"1"} as unknown as NativeGraph;
  const show=Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype,"showModal");
  Object.defineProperty(HTMLDialogElement.prototype,"showModal",{configurable:true,value(){this.open=true;}});
  try{
    for(const final of [null,new NativeGraphDemoApiError("private","denied",403),
      new NativeGraphDemoApiError("private","invalid_managed_world_response",502)]){
      const read=vi.fn().mockRejectedValueOnce(final?new NativeGraphDemoApiError("private","gateway",504):new TypeError("private"));
      if(final)read.mockRejectedValueOnce(final);
      else read.mockResolvedValueOnce({claims:[],groups:[],related:[],narrative:{sessions:[],unplaced:0}});
      const app=render(<GraphPaths graph={graph} read={read} storyOpen initial={null} inspect={vi.fn()}/>);
      expect(await screen.findByRole("alert")).not.toHaveTextContent("private");
      expect(read).toHaveBeenCalledTimes(1);
      fireEvent.click(screen.getByRole("button",{name:"Retry connections"}));
      if(final)expect(await screen.findByRole("alert")).toHaveTextContent(final.status===403?"Check your sign-in":"refresh the graph");
      else expect(await screen.findByText(/No matching recap/)).toBeVisible();
      expect(screen.queryByText("Retry connections")).toBeNull();
      expect(read).toHaveBeenCalledTimes(2);
      expect(read.mock.calls[1][0]).toBe(graph);
      expect(read.mock.calls[0][1].aborted).toBe(true);
      app.unmount();
    }
  }finally{
    if(show)Object.defineProperty(HTMLDialogElement.prototype,"showModal",show);
    else Reflect.deleteProperty(HTMLDialogElement.prototype,"showModal");
  }
});

it("bounds qualified cues in reading order without displacing a decision",async()=>{
  const {Story}=await import("./Story");
  const graph={nodes:["First report","He takes it there","They plan to stay","Courier","Parcel","Middle report"].map((name,i)=>({id:String(i),name}))} as NativeGraph;
  const claims:Paths["claims"]=["0","5","1","2"].map(id=>({id,session:1,kind:"event",roles:[["3","actor",0],["4","target",0]],
    standing:"reported",predicate:"carries",modality:id==="2"?"plan":"attempt",category:null,uncertainty:"Delivery unknown"}));
  const base={actions:[],activity:"scene",activities:[],reason:"shared passage"};
  const sessions=[{campaign:"east-c1",session:1,source:"s",links:[],
    segments:[{...base,id:"x",members:["0","5","1"],highlights:[]},{...base,id:"y",members:["2"],highlights:["2"]}],
    positions:Object.fromEntries(claims.map(({id},index)=>[id,{line:1,scene:"Road",order:"",index,development:"wording" as const}]))}];
  render(<Story graph={graph} initial={null} paths={{claims,groups:[],related:[],narrative:{sessions,unplaced:0}}} inspect={vi.fn()}/>);
  const cues=screen.getAllByText(/^Recap cue ·/);
  expect(cues).toHaveLength(2);
  const summary=cues[0].closest("summary");
  for(const field of ["He takes it there","Delivery unknown","actor · Courier","predicate · carries","target · Parcel","reported","attempt"])
    expect(summary).toHaveTextContent(field);
  expect(summary).toHaveTextContent(/First report.*He takes it there/);
  expect(summary).not.toHaveTextContent("Middle report");
  const pinned=screen.getAllByText("They plan to stay").find(x=>x.closest("summary"));
  for(const field of ["actor · Courier","predicate · carries","target · Parcel","Delivery unknown","reported","plan"])
    expect(pinned).toHaveTextContent(field);
});

it.each([
  ["revises",true,"Action cue"],
  ["revises",false,"Marked as revising"],
  ["resolves",false,"Marked as resolving"],
] as const)("shows %s once beside the collapsed scene with action flag %s",async(cue,action,label)=>{
  const {Story}=await import("./Story");
  const graph={nodes:["Opening","Two charges","The guard retreats","Rider"].map((name,i)=>({id:String(i),name}))} as NativeGraph;
  const claims:Paths["claims"]=["0","1","2"].map(id=>({id,session:8,kind:"event",roles:[["3","actor",0]],
    standing:"reported",predicate:"moves",modality:"completed",category:null,uncertainty:id==="1"?"Target uncertain":null}));
  const segment={id:"x",members:["0","1","2"],actions:action?["1","2"]:["2"],activity:"combat",activities:[],highlights:["0","2"],reason:"combat cues"};
  const session={campaign:"north-c1",session:8,source:"source",links:[],segments:[segment],
    positions:Object.fromEntries(claims.map((c,index)=>[c.id,{line:9,scene:"Gate",order:"first",index,
      development:index===1?cue:undefined}]))};
  const inspect=vi.fn();
  render(<Story graph={graph} initial={null} paths={{claims,groups:[],related:[],narrative:{sessions:[session],unplaced:0}}} inspect={inspect}/>);
  const toggle=screen.getByText("Inspect 1 highlight · completed");
  fireEvent.click(toggle);
  const list=toggle.closest("details")!;
  expect(list).toHaveTextContent(label);
  expect(list).toHaveTextContent("Two charges");
  expect(list).toHaveTextContent("Target uncertain");
  expect(list).toHaveTextContent("actor · Rider");
  expect(list).not.toHaveTextContent("The guard retreats");
  fireEvent.click(within(list).getByRole("button",{name:"Inspect evidence ↗"}));
  expect(inspect).toHaveBeenCalledWith("1");
});

it("opens a direct session without reading the canvas and rejects newer inspection results",async()=>{
  const {DirectSessions}=await import("./DirectSessions");
  const scope={managed_world_id:"managed",native_world_id:"n",binding_version:1,revision_id:"r",scope_mode:"world",campaign_id:null};
  const claims:Paths["claims"]=[{id:"claim",session:1,kind:"event",roles:[["role","actor",0]],
    standing:"reported",predicate:"arrives",modality:"completed",category:null,uncertainty:null}];
  const session={campaign:"c1",session:1,source:"source",links:[],segments:[{id:"s",members:["claim"],actions:[],
    activity:"scene",activities:[],highlights:[],reason:"single"}],positions:{claim:{line:1,index:0,order:"",scene:"River"}}};
  const api={readGraph:vi.fn(),readSessions:vi.fn().mockResolvedValue({scope,labels:new Map([["claim","Arrives"],["role","Scout"]]),
    paths:{claims,groups:[],related:[],narrative:{sessions:[session],unplaced:0}}}),
    inspectCurrentNode:vi.fn().mockResolvedValue({scope:{...scope,revision_id:"later"}})};
  const old=Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype,"showModal");
  Object.defineProperty(HTMLDialogElement.prototype,"showModal",{configurable:true,value(){this.open=true;}});
  try{
    render(<DirectSessions api={api as unknown as import("./nativeGraphDemoApi").NativeGraphDemoApi}
      world="managed" title="Managed" scope="owner"/>);
    fireEvent.click(await screen.findByText("River"));
    fireEvent.click(screen.getByRole("button",{name:"Inspect claim ↗"}));
    expect(await screen.findByRole("alert")).toHaveTextContent("Evidence unavailable");
    expect(api.readGraph).not.toHaveBeenCalled();
    expect(api.inspectCurrentNode).toHaveBeenCalledWith("claim",expect.any(AbortSignal));
  }finally{
    if(old)Object.defineProperty(HTMLDialogElement.prototype,"showModal",old);
    else Reflect.deleteProperty(HTMLDialogElement.prototype,"showModal");
  }
});

it("only offers manual Sessions retry after interruption",async()=>{
  const {DirectSessions}=await import("./DirectSessions");
  const {NativeGraphDemoApiError}=await import("./nativeGraphDemoApi");
  for(const [status,code,message] of [[403,"denied","sign-in"],[502,"invalid_managed_world_response","verified"],[504,"gateway","finish loading"]] as const){
    const readSessions=vi.fn().mockRejectedValue(new NativeGraphDemoApiError("private",code,status));
    const view=render(<DirectSessions api={{readSessions} as unknown as import("./nativeGraphDemoApi").NativeGraphDemoApi}
      world="w" title="Test" scope="owner"/>);
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.getByRole("alert")).not.toHaveTextContent("private");
    if(status===504){
      fireEvent.click(screen.getByRole("button",{name:"Retry"}));
      await screen.findByRole("alert");
      expect(readSessions).toHaveBeenCalledTimes(2);
    }else expect(screen.queryByRole("button",{name:"Retry"})).toBeNull();
    view.unmount();
  }
});

it("opens exact recent cards first, then applies a typed search to all Connections", async()=>{
  const {DirectConnections}=await import("./DirectSessions");
  const scope={managed_world_id:"managed",native_world_id:"n",binding_version:1,revision_id:"r",scope_mode:"world",campaign_id:null};
  const claim=(id:string,role:string):Paths["claims"][number]=>({
    id,kind:"event",session:1,roles:[[role,"actor",0]],standing:"reported",
    predicate:"arrives",modality:"completed",category:null,uncertainty:null,
  });
  const first=claim("one","scout"), second=claim("two","captain");
  const readSessions=vi.fn().mockResolvedValueOnce({
    scope, preview:true, labels:new Map([["one","Recent arrival"],["scout","Scout"]]),
    paths:{claims:[first],groups:[],related:[]},
  });
  let complete!:(result:unknown)=>void;
  readSessions.mockReturnValueOnce(new Promise(resolve=>{complete=resolve;}));
  const readGraph=vi.fn();
  const view=render(<DirectConnections api={{readGraph,readSessions} as unknown as import("./nativeGraphDemoApi").NativeGraphDemoApi}
    world="managed" title="Managed" scope="owner"/>);
  expect(await screen.findByText("Recent arrival")).toBeVisible();
  expect(screen.getByRole("button",{name:"Inspect claim ↗"})).toBeEnabled();
  expect(screen.getByRole("button",{name:"Directory"})).toBeDisabled();
  fireEvent.change(screen.getByRole("searchbox",{name:"Find connections"}),{target:{value:"captain"}});
  expect(screen.getByText("Recent arrival")).toBeVisible();
  complete({
    scope,labels:new Map([["one","Recent arrival"],["scout","Scout"],["two","Earlier departure"],["captain","Captain"]]),
    paths:{claims:[first,second],groups:[],related:[],narrative:{sessions:[],unplaced:2}},
  });
  expect(await screen.findByText("Earlier departure")).toBeVisible();
  expect(screen.getByText("1 of 2 statements")).toBeVisible();
  expect(screen.queryByText("Recent arrival")).toBeNull();
  expect(screen.getByRole("button",{name:"Directory"})).toBeEnabled();
  expect(readSessions.mock.calls).toEqual([[expect.any(AbortSignal),true],[expect.any(AbortSignal)]]);
  expect(readGraph).not.toHaveBeenCalled();
  view.unmount();
  expect(readSessions.mock.calls[0][0].aborted).toBe(true);
});

it.each([504,403])("keeps a recent preview only for a transport failure (%s)",async status=>{
  const {DirectConnections}=await import("./DirectSessions");
  const {NativeGraphDemoApiError}=await import("./nativeGraphDemoApi");
  const readSessions=vi.fn()
    .mockResolvedValueOnce({preview:true,labels:new Map([["one","Recent arrival"],["actor","Scout"]]),
      paths:{claims:[{id:"one",kind:"event",session:1,roles:[["actor","actor",0]]}],groups:[],related:[]}})
    .mockRejectedValueOnce(new NativeGraphDemoApiError("private",status===504?"gateway":"denied",status));
  render(<DirectConnections api={{readSessions} as unknown as import("./nativeGraphDemoApi").NativeGraphDemoApi}
    world="managed" title="Managed" scope="owner"/>);
  expect(await screen.findByRole("alert")).toHaveTextContent(status===504?"finish loading":"sign-in");
  if(status===504){
    expect(screen.getByText("Recent arrival")).toBeVisible();
    expect(screen.getByRole("button",{name:"Retry"})).toBeEnabled();
  }else{
    expect(screen.queryByText("Recent arrival")).toBeNull();
  }
});
