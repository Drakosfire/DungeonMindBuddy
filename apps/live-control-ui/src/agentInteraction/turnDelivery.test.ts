import {expect, it} from "vitest";
import {newlySavedPassage} from "./turnDelivery";
import type {ActiveConversationMessages} from "../api/conversationLibraryApi";

it("observes a new saved passage once without treating history or repeated acceptance as a new edit",()=>{
  const passage={document_id:"page",turn_id:"edit",title:"Lamps"};
  const completed={sequence:2,status:"completed",turn_id:"edit",saved_passage:passage};
  const page={world_id:"world",conversation_id:"chat",active_conversation_id:"chat",
    messages:[completed,{sequence:1,turn_id:"offer",status:"completed"}]} as ActiveConversationMessages;
  const pending={...page,messages:[{...page.messages[0]!,status:"unconfirmed" as const,saved_passage:undefined}]};
  expect(newlySavedPassage(pending,page)).toEqual(passage);
  expect(newlySavedPassage({...page,messages:page.messages.slice(1)},page)).toEqual(passage);
  expect(newlySavedPassage(undefined,page)).toBeUndefined();
  expect(newlySavedPassage(page,page)).toBeUndefined();
  expect(newlySavedPassage({...pending,world_id:"other"},page)).toBeUndefined();
  expect(newlySavedPassage({...pending,conversation_id:"other"},page)).toBeUndefined();
  expect(newlySavedPassage(page,{...page,messages:[{...page.messages[0]!,sequence:3,turn_id:"repeat"}]})).toBeUndefined();
});
