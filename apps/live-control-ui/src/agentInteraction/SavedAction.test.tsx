import * as drafts from "../api/conversationDraftApi";
import {ConversationDraftEditor} from "./ConversationDraftEditor";
import {DraftEditors,draftKey} from "./DraftEditors";
import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, expect, it, vi} from "vitest";
import * as api from "../api/conversationLibraryApi";
import {SavedAction} from "./SavedAction";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });
const change = {before:"Three", after:"Seven"};
const passage = {turn_id:"turn", document_id:"doc", title:"Riverglass", change};
function setup(error: Error, mismatch = "") {
  const post = vi.spyOn(api,"undoSavedAction").mockRejectedValue(error);
  const read = vi.spyOn(api,"readActiveConversationMessages").mockResolvedValue({
    world_id:"world", conversation_id:mismatch === "conversation" ? "other" : "chat",
    messages:[{turn_id:mismatch === "turn" ? "other" : "turn",status:"completed",
      saved_passage:{...passage,document_id:mismatch === "document" ? "other" : "doc",
        change:{...change, after:mismatch === "change" ? "Eight" : "Seven",
          undo:mismatch === "missing" ? undefined : {operation_id:"inverse",receipt:"42"}}}}],
  } as api.ActiveConversationMessages);
  if (mismatch === "failed read") read.mockRejectedValue(Object.assign(new Error(), {status:409}));
  render(<SavedAction world="world" conversation="chat" turn="turn" passage={passage} summary={null}/>);
  fireEvent.click(screen.getByRole("button",{name:"Undo"}));
  return {post,read};
}

it("recovers an interrupted Undo from the saved passage without another write",async()=>{
  const {post,read}=setup(new Error("lost reply"));
  expect(await screen.findByText("Undone")).toBeVisible();
  expect(read).toHaveBeenCalledTimes(1);
  expect(post).toHaveBeenCalledTimes(1);
});
it.each(["conversation","turn","document","change","missing","failed read"])("requires matched receipt for %s",async mismatch=>{
  const {post}=setup(new Error("lost reply"),mismatch);
  expect(await screen.findByRole("button",{name:"Check Undo"})).toBeEnabled();
  expect(post).toHaveBeenCalledTimes(1);
});
it.each([401,403,404,409])("preserves explicit failure %s",async status=>{
  const {read}=setup(Object.assign(new Error(),{status}));
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(read).not.toHaveBeenCalled();
});

it.each(["creation", "different turn"])("omits Show change for %s", kind=>{
  const documentLink = {...passage, work_revision_id:"revision",
    turn_id:kind==="creation" ? "turn" : "different",
    change:{before:kind==="creation" ? null : "Before",after:"After"}};
  render(<SavedAction world="world" turn="turn" documentLink={documentLink} summary={null}/>);
  expect(screen.getByRole("link",{name:"Open Riverglass ↗"})).toBeVisible();
  expect(screen.queryByRole("link",{name:"Show change ↗"})).toBeNull();
});

it.each([true, false])("opens the saved Adventure card and keeps Undo (creation %s)", async (created) => {
  const turn = crypto.randomUUID();
  const documentLink = {turn_id:turn, document_id:crypto.randomUUID(), work_revision_id:crypto.randomUUID(),
    title:"Crossing", plan_scene_id:"scene:harbor", change:created ? {...change,before:null} : change};
  const row = {turn_id:turn,provenance:{capability_reply:true}};
  expect(api.isSavedDocument(documentLink,row)).toBe(true);
  for (const plan_scene_id of [null, "beat:harbor", "scene:a&run=b", ""])
    expect(api.isSavedDocument({...documentLink,plan_scene_id},row)).toBe(false);
  expect(api.isSavedDocument(documentLink,{...row,turn_id:crypto.randomUUID()})).toBe(false);
  vi.spyOn(api,"undoSavedAction").mockRejectedValue(new Error("lost reply"));
  vi.spyOn(api,"readActiveConversationMessages").mockResolvedValue({
    world_id:"world", conversation_id:"chat", messages:[{...row,status:"completed",saved_document:{
      ...documentLink,plan_scene_id:"scene:other",change:{...change,undo:{operation_id:"inverse",receipt:"42"}},
    }}],
  } as unknown as api.ActiveConversationMessages);
  render(<SavedAction world="world" turn={turn} conversation="chat" documentLink={documentLink} summary={null}/>);
  expect(screen.getByRole("link")).toHaveAttribute("href",
    "/adventure?world=world&documentId="+documentLink.document_id+"&card=scene%3Aharbor&view=cards");
  fireEvent.click(screen.getByRole("button",{name:"Undo"}));
  expect(await screen.findByRole("button",{name:"Check Undo"})).toBeEnabled();
});


it("opens a single current editor at either receipt and undoes using the instruction",async()=>{
  const scope={worldId:"world",conversationId:"chat",turnId:"producer",draftNumber:2};
  const link={kind:"chat_draft" as const,turn_id:"turn",producer_turn_id:"producer",draft_number:2,revision:5,change};
  const edits=new Map();
  const open=vi.spyOn(drafts,"openConversationDraft").mockResolvedValue({revision:5,markdown:"Saved"});
  let finish!:()=>void;
  const pending=new Promise<void>(resolve=>{finish=resolve;});
  const undo=vi.spyOn(api,"undoSavedAction").mockImplementation(async()=>{
    await pending;
    return {operation_id:"key",receipt:"inverse"};
  });
  render(<DraftEditors>
    <ConversationDraftEditor scope={scope} edits={edits}/>
    <SavedAction world="world" conversation="chat" turn="turn" summary={null} documentLink={link} edits={edits}/>
  </DraftEditors>);
  expect(screen.queryByRole("link")).toBeNull();
  expect(open).not.toHaveBeenCalled();
  fireEvent.click((await screen.findAllByText("Open draft 2")).at(0)!);
  fireEvent.change(await screen.findByDisplayValue("Saved"),{target:{value:"Local"}});
  fireEvent.click(await screen.findByText("Open draft 2"));
  expect(await screen.findByDisplayValue("Local")).toHaveFocus();
  expect(screen.getAllByRole("textbox")).toHaveLength(1);
  expect(open).toHaveBeenLastCalledWith(scope);
  fireEvent.click(screen.getByRole("button",{name:"Undo"}));
  const producer=await screen.findByText("Open draft 2 (unsaved edits)");
  fireEvent.click(producer);
  expect(await screen.findByRole("alert")).toHaveTextContent("busy");
  expect(open).toHaveBeenCalledTimes(2);
  open.mockResolvedValue({revision:6,markdown:"Restored"});
  finish();
  await screen.findByText("Undone");
  expect(undo).toHaveBeenCalledWith("world","chat","turn");
  expect(edits.size).toBe(1);
  fireEvent.click(producer);
  expect(await screen.findByDisplayValue("Local")).toBeVisible();
  expect(screen.getByRole("alert")).toHaveTextContent("changed elsewhere");
  fireEvent.click(screen.getByText("Discard local edits and reopen"));
  expect(await screen.findByDisplayValue("Restored")).toBeVisible();
  expect(screen.getByText(/Revision 6/)).toBeVisible();
});

import * as runs from "../api/liveApi";
import * as reviews from "../playSurface/review/sessionReviewApi";
import type {SavedPlayEdit,WorldPlayRunRecordV2} from "../api/types";
const play:SavedPlayEdit={kind:"play_field",turn_id:"turn",run_id:"run",scene_id:"scene:gate",
  field:"scene_note",run_revision:3,review_revision:0,change};

it("shows the addressed scene on demand and marks newer text",async()=>{
  const read=vi.spyOn(runs,"getWorldPlayRun").mockResolvedValue({run_revision:5,
    progress:{notes_by_element_id:{"scene:gate":"Saved at gate","scene:other":"Other"}}} as unknown as WorldPlayRunRecordV2);
  render(<SavedAction world="world" conversation="chat" turn="turn" documentLink={play} summary={null}/>);
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Show change"}));
  expect(await screen.findByText("Saved at gate")).toBeVisible();
  expect(read).toHaveBeenCalledWith("run","world");
  expect(screen.getByText(/latest saved text at revision 5/)).toBeVisible();
  expect(screen.queryByText("Other")).toBeNull();
});

it("shows the saved review without navigating or changing the active run",async()=>{
  const read=vi.spyOn(reviews,"readSessionReview").mockResolvedValue({world_id:"world",run_id:"run",source_changed:false,
    review:{revision:2,status:"ended",final_thoughts:"Closing line"} as reviews.SessionReview});
  render(<SavedAction world="world" conversation="chat" turn="turn" summary={null}
    documentLink={{...play,scene_id:null,field:"closing_reflections",review_revision:2}}/>);
  fireEvent.click(screen.getByRole("button",{name:"Show change"}));
  expect(await screen.findByText("Closing line")).toBeVisible();
  expect(read).toHaveBeenCalledWith("run","world");
  expect(screen.queryByRole("link")).toBeNull();
});

it.each([true,false])("matches the Play field on interrupted Undo (%s)",async same=>{
  const post=vi.spyOn(api,"undoSavedAction").mockRejectedValue(new Error("lost"));
  vi.spyOn(api,"readActiveConversationMessages").mockResolvedValue({world_id:"world",conversation_id:"chat",
    messages:[{turn_id:"turn",status:"completed",saved_document:{...play,scene_id:same?play.scene_id:"scene:other",
      change:{...change,undo:{operation_id:"inverse",receipt:"42"}}}}]} as api.ActiveConversationMessages);
  render(<SavedAction world="world" conversation="chat" turn="turn" summary={null} documentLink={play}/>);
  fireEvent.click(screen.getByRole("button",{name:"Undo"}));
  expect(await screen.findByText(same?"Undone":"Check Undo")).toBeVisible();
  expect(post).toHaveBeenCalledTimes(1);
});

it("drops the first field snapshot on Undo of the second edit and reopens restored text",async()=>{
  const run=(run_revision:number,text:string)=>({run_revision,progress:{notes_by_element_id:{"scene:gate":text}}} as unknown as WorldPlayRunRecordV2);
  vi.spyOn(runs,"getWorldPlayRun").mockResolvedValueOnce(run(4,"Corrected")).mockResolvedValueOnce(run(5,"Original"));
  vi.spyOn(api,"undoSavedAction").mockResolvedValue({operation_id:"key",receipt:"inverse"});
  render(<>
    <SavedAction world="world" conversation="chat" turn="turn" summary={null} documentLink={play}/>
    <SavedAction world="world" conversation="chat" turn="next" summary={null}
      documentLink={{...play,turn_id:"next",run_revision:4}}/>
  </>);
  fireEvent.click(screen.getAllByRole("button",{name:"Show change"})[0]);
  expect(await screen.findByText("Corrected")).toBeVisible();
  fireEvent.click(screen.getAllByRole("button",{name:"Undo"})[1]);
  expect(await screen.findByText("Undone")).toBeVisible();
  expect(screen.queryByText("Corrected")).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Show change"}));
  expect(await screen.findByText("Original")).toBeVisible();
});

import * as combatApi from "../combat/combatApi";
import type {SavedCombatEdit} from "../api/types";
const note:SavedCombatEdit={kind:"combat_note",turn_id:"turn",encounter_id:"encounter",
  participant_id:"east",field:"notes",revision:2,change};

it.each(["match","missing","duplicate","stale","foreign","empty","literal"])("reads the exact Combat note on demand (%s)",async mode=>{
  const row={id:"east",name:"Guard",notes:mode==="empty"?"":mode==="literal"?"Empty":"Check the seal"};
  const record={encounter_id:"encounter",world_id:mode==="foreign"?"other":"world",revision:mode==="stale"?1:3,
    draft:{title:"West gate",entities:[{id:"west",name:"Guard",notes:"Sibling"},
      ...(mode==="missing"?[]:mode==="duplicate"?[row,row]:[row])]}};
  const read=vi.spyOn(combatApi,"getAnyWorldCombatEncounter")
    .mockResolvedValue(record as unknown as Awaited<ReturnType<typeof combatApi.getAnyWorldCombatEncounter>>);
  render(<SavedAction world="world" conversation="chat" turn="turn" documentLink={note} summary={null}/>);
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Show change"}));
  if(mode==="empty"){
    expect(await screen.findByText("No saved text.")).toBeVisible();
  }else if(mode==="literal"){
    expect(await screen.findByText("Empty")).toBeVisible();
    expect(screen.queryByText("No saved text.")).toBeNull();
  }else if(mode==="match"){
    expect(await screen.findByText("Check the seal")).toBeVisible();
    expect(screen.getByText("West gate · Guard")).toBeVisible();
    expect(screen.getByText(/latest saved text at revision 3/)).toBeVisible();
  }else{
    expect(await screen.findByRole("alert")).toHaveTextContent("unavailable");
    expect(screen.queryByText("Check the seal")).toBeNull();
  }
  expect(read).toHaveBeenCalledWith("world","encounter");
  expect(screen.queryByText("Sibling")).toBeNull();
});

it.each([true,false])("recovers Undo only for the same Combat participant (%s)",async same=>{
  vi.spyOn(api,"undoSavedAction").mockRejectedValue(new Error("lost"));
  vi.spyOn(api,"readActiveConversationMessages").mockResolvedValue({world_id:"world",conversation_id:"chat",
    messages:[{turn_id:"turn",status:"completed",saved_document:{...note,participant_id:same?"east":"west",
      change:{...change,undo:{operation_id:"inverse",receipt:"42"}}}}]} as api.ActiveConversationMessages);
  render(<SavedAction world="world" conversation="chat" turn="turn" summary={null} documentLink={note}/>);
  fireEvent.click(screen.getByRole("button",{name:"Undo"}));
  expect(await screen.findByText(same?"Undone":"Check Undo")).toBeVisible();
});

it.each([true,false])("refreshes an open draft after a receipt without replacing typing (typing=%s)",async typing=>{
  const scope={worldId:"world",conversationId:"chat",turnId:"producer",draftNumber:2};
  let finish!:(value:{revision:number;markdown:string})=>void;
  const open=vi.spyOn(drafts,"openConversationDraft").mockResolvedValueOnce({revision:2,markdown:"First"})
    .mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
  const view=(revision:number)=><DraftEditors revisions={new Map([[draftKey(scope),revision]])}>
    <ConversationDraftEditor scope={scope} edits={edits}/>
  </DraftEditors>;
  const edits=new Map();
  const mounted=render(view(2));
  fireEvent.click(screen.getByText("Open draft 2"));
  const field=await screen.findByDisplayValue("First");
  mounted.rerender(view(3));
  expect(open).toHaveBeenCalledTimes(2);
  if(typing)fireEvent.change(field,{target:{value:"Local"}});
  finish({revision:3,markdown:"First and second"});
  expect(await screen.findByDisplayValue(typing?"Local":"First and second")).toBe(field);
  if(typing)expect(await screen.findByText(/Your edits are still here/)).toBeTruthy();
});
