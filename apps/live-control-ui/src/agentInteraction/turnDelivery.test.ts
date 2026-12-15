import {expect, it} from "vitest";
import {newlySavedDocuments} from "./turnDelivery";
import type {ActiveConversationMessages} from "../api/conversationLibraryApi";

it("observes a new saved passage once without treating history or repeated acceptance as a new edit",()=>{
  const passage={document_id:"page",turn_id:"edit",title:"Lamps"};
  const completed={sequence:2,status:"completed",turn_id:"edit",saved_passage:passage};
  const page={world_id:"world",conversation_id:"chat",active_conversation_id:"chat",
    messages:[completed,{sequence:1,turn_id:"offer",status:"completed"}]} as ActiveConversationMessages;
  const pending={...page,messages:[{...page.messages[0]!,status:"unconfirmed" as const,saved_passage:undefined}]};
  expect(newlySavedDocuments(pending,page)).toEqual(new Set(["page"]));
  expect(newlySavedDocuments({...page,messages:page.messages.slice(1)},page)).toEqual(new Set(["page"]));
  expect(newlySavedDocuments(undefined,page)).toEqual(new Set());
  expect(newlySavedDocuments(page,page)).toEqual(new Set());
  expect(newlySavedDocuments({...pending,world_id:"other"},page)).toEqual(new Set());
  expect(newlySavedDocuments({...pending,conversation_id:"other"},page)).toEqual(new Set());
  expect(newlySavedDocuments(page,{...page,messages:[{...page.messages[0]!,sequence:3,turn_id:"repeat"}]})).toEqual(new Set());

  const question = {...page.messages[1]!,sequence:3,turn_id:"question"};
  const batch = {...page,messages:[question,...page.messages]};
  expect(newlySavedDocuments({...pending,messages:[question,...pending.messages]},batch)).toEqual(new Set(["page"]));
  expect(newlySavedDocuments({...page,messages:page.messages.slice(1)},batch)).toEqual(new Set(["page"]));
  expect(newlySavedDocuments({...page,messages:[question]},batch)).toEqual(new Set());
});
