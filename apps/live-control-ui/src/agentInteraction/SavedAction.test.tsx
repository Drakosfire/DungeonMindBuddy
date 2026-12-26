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

it("opens the saved Adventure card and keeps Undo in the conversation", async () => {
  const turn = crypto.randomUUID();
  const documentLink = {turn_id:turn, document_id:crypto.randomUUID(), work_revision_id:crypto.randomUUID(),
    title:"Crossing", plan_scene_id:"scene:harbor", change};
  const row = {turn_id:turn,provenance:{capability_reply:true}};
  expect(api.isSavedDocument(documentLink,row)).toBe(true);
  for (const plan_scene_id of [null, "beat:harbor", "scene:a&run=b", ""])
    expect(api.isSavedDocument({...documentLink,plan_scene_id},row)).toBe(false);
  expect(api.isSavedDocument({...documentLink,change:{...change,before:null}},row)).toBe(false);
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
