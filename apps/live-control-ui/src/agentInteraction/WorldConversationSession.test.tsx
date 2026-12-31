import {Editor} from "@tiptap/core";
import StarterKit from "@tiptap/starter-kit";
import {BuildSelectionTools} from "../buildSurface/BuildEditorToolsPanel";
import {WorldConversationDock} from "./WorldConversationDock";
import {StrictMode} from "react";
import {act, cleanup, fireEvent, render, screen, waitFor} from "@testing-library/react";
import {afterEach, beforeEach, expect, it, onTestFinished, vi} from "vitest";
import {BoundWorldConversation, WorldRegistrationProvider, useDiscussionOrigin} from "./WorldAgentConversation";
import {registerWorkspace} from "./WorldConversationSession";
import type {DiscussionRequest} from "../api/buildConstructionStream";
import {newConversationRequestFingerprint} from "./conversationSelection";
import {LiveApiError,getWorldAgentNewConversationStatus,postWorldAgentNewConversation,apiFetch,getWorldTurnOutcome,authenticatedApiFetch} from "../api/liveApi";
import {postSavedDiscussion} from "../api/worldTurnApi";

vi.mock("../api/liveApi",async original => ({
  ...await original<typeof import("../api/liveApi")>(),
  postWorldAgentNewConversation:vi.fn(),getWorldAgentNewConversationStatus:vi.fn(),
  apiFetch:vi.fn(), authenticatedApiFetch:vi.fn(), getWorldTurnOutcome:vi.fn(),
}));
vi.mock("../api/worldTurnApi",() => ({postSavedDiscussion:vi.fn()}));

const id = "718d230c-1c12-4795-b4ab-8ef21ef13612";
const page = {schema:"dmb_active_conversation_messages_v5",world_id:"world",
  conversation_state:"active",active_conversation_id:id,conversation_id:id,
  pointer_revision:3,messages:[],next_before_sequence:null} as const;
const history = vi.mocked(authenticatedApiFetch);
function payload(body:unknown) {
  return {response:Response.json(body)} as Awaited<ReturnType<typeof authenticatedApiFetch>>;
}
const post = vi.mocked(postSavedDiscussion);
const world = "world";
const initial = {account:"local",world,origin:{surface:"build",instance:"page"},draftKey:"build:page"} as const;

function response(request:DiscussionRequest, sequence:number) {
  const {turn_id:key, surface, message} = request;
  const id = request.conversation_baseline.expected_active_conversation_id ?? page.conversation_id;
  const turn = crypto.randomUUID();
  const answer = "Answer " + sequence;
  return {turn_id:key,client_thread_id:key,owner_scope:{owner_id:world},surface,
    conversation:{conversation_id:id}, answer:{text:answer},
    saved_turn:{schema:"dmb_saved_turn_v1",turn_id:turn,trace_ref:{turn_id:turn},client_thread_id:key,
      client_turn_id:key,world_id:world,conversation_id:id,sequence,revision:2,status:"completed",
      user_text:message,assistant_text:answer,idempotency_key:crypto.randomUUID(),attachments:[] as {kind:string;value:unknown}[],
      provenance:{world_id:world,surface_id:surface.surface_id,surface_instance_id:surface.instance_id,
        surface_resolution:"resolved",primary_work:{resolution:"absent"}}}};
}

type Registration = Parameters<typeof useDiscussionOrigin>[0];
function Mounted({surface}:{surface:Registration}) {
  const registration = useDiscussionOrigin(surface,"local",world);
  return <BoundWorldConversation workspace={registration}/>;
}

function host(value:Registration) {
  return <StrictMode><WorldRegistrationProvider worldId={world}>
    <Mounted surface={value}/>
  </WorldRegistrationProvider></StrictMode>;
}

function send(text:string,enter=false) {
  const input = screen.getByRole("textbox");
  fireEvent.change(input,{target:{value:text}});
  if (enter) fireEvent.keyDown(input,{key:"Enter"});
  else fireEvent.click(screen.getByRole("button",{name:"Send message"}));
  expect(input).toHaveValue("");
  expect(screen.getByText(text)).toBeVisible();
}

function serveHistory(messages:unknown) {
  history.mockImplementation(async url=>payload(String(url).includes("view=selection")
    ? {...vacantSelection,active_conversation_id:id} : messages));
}

beforeEach(() => {
  serveHistory(page);
  post.mockImplementation(async request => response(request,post.mock.calls.length));
});
afterEach(() => {
  cleanup();
  sessionStorage.clear();
  localStorage.clear();
  vi.resetAllMocks();
});

it("accepts through the World host before history resolves and retains the original workspace", async () => {
  let ready!:()=>void;
  const blocked = new Promise<void>(resolve => {ready=resolve;});
  history.mockImplementation(async () => {await blocked;return payload(page);});
  const view = render(host("build"));
  send("The house walks.");
  view.rerender(host("plan"));
  send("Correction. It floats.",true);
  expect(post).not.toHaveBeenCalled();
  await act(async () => ready());
  await screen.findByText("Answer 2");
  view.rerender(host("play"));
  send("How could the party tell?");
  await screen.findByText("Answer 3");
  view.rerender(host("build"));
  expect(screen.getAllByRole("listitem")).toHaveLength(3);
  expect(post.mock.calls.map(([r]) => r.surface.surface_id)).toEqual(["build","plan","play"]);
  expect(post.mock.calls[2][0].conversation_baseline.observed_reply_id).toBeTruthy();
  expect(new Set(post.mock.calls.map(([r]) => r.turn_id)).size).toBe(3);
});

it("preserves in-flight delivery when switching and refuses an unrelated registration", async () => {
  let finish!:()=>void;
  post.mockImplementationOnce(request => new Promise(resolve => {
    finish = () => resolve(response(request,1));
  }));
  const view = render(host(initial));
  send("Keep this answer.");
  await waitFor(() => expect(post).toHaveBeenCalledOnce());
  view.rerender(host({...initial,origin:{surface:"play",instance:"session"},draftKey:"play:session"}));
  send("Continue here.",true);
  expect(post.mock.calls[0][1].aborted).toBe(false);
  await act(async () => finish());
  await screen.findByText("Answer 2");
  expect(screen.getByText("Answer 1")).toBeVisible();
  view.rerender(host({...initial,account:"somebody else"}));
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByText("Answer 1")).toBeNull();
});

it("does not inspect a failing editor to accept independent discussion", async () => {
  const read = vi.fn(() => {throw new Error("editor offline");});
  render(host({...initial,draftReader:{current:()=>true,read}}));
  send("Give me an entrance.");
  await screen.findByText("Answer 1");
  expect(read).not.toHaveBeenCalled();
  expect(post.mock.calls[0][0].primary_work).toBeNull();
});

it.each([false,true])("rechecks a paused destination on a later Send without replay or refocus (Enter %s)",async enter=>{
  vi.useFakeTimers();
  try {
    history.mockRejectedValue(new TypeError("history and pointer unavailable"));
    const view=render(host("build"));
    send("The ferry cannot stop.",!enter);
    await act(async()=>{await vi.advanceTimersByTimeAsync(180_000);});
    expect(screen.getByRole("button",{name:"Check conversation"})).toBeEnabled();
    expect(post).not.toHaveBeenCalled();

    history.mockClear();
    serveHistory(page);
    view.rerender(host("plan"));
    await act(async()=>{await vi.advanceTimersByTimeAsync(20_000);});
    expect(history).not.toHaveBeenCalled();
    send("Who notices first?",enter);
    await act(async()=>{await vi.advanceTimersByTimeAsync(1);});
    expect(post.mock.calls.map(([r])=>[r.message,r.surface.surface_id])).toEqual([
      ["The ferry cannot stop.","build"],["Who notices first?","plan"],
    ]);
    expect(post.mock.calls.every(([r])=>r.conversation_baseline.expected_active_conversation_id===id)).toBe(true);
    expect(new Set(post.mock.calls.map(([r])=>r.turn_id)).size).toBe(2);
    expect(screen.getByText("Answer 2")).toBeVisible();
    expect(screen.queryByRole("button",{name:"Check conversation"})).toBeNull();
  } finally {vi.useRealTimers();}
});

it("keeps intake open on unreadable history without dispatching across Worlds", async () => {
  history.mockImplementation(async () => payload({...page,world_id:"foreign"}));
  render(host(initial));
  send("First");
  await act(async () => {});
  send("Second",true);
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
  expect(post).not.toHaveBeenCalled();
});

it("degrades a requested, throwing editor to unavailable and delivers the follow-up", async () => {
  const read = vi.fn(() => {throw new Error("editor offline");});
  post.mockImplementationOnce(async (request,_signal,_dispatch,_preview,onDraft) => {
    onDraft?.({client_turn_id:request.turn_id,world_id:world,request_id:crypto.randomUUID(),
      turn_id:crypto.randomUUID(),attempt:1,...request.surface},()=>true);
    return response(request,1);
  });
  render(host({...initial,draftReader:{current:()=>true,read}}));
  send("Read this passage.");
  await screen.findByText("Answer 1");
  expect(read).toHaveBeenCalledOnce();
  expect(apiFetch).toHaveBeenCalledOnce();
  expect(JSON.parse(String(vi.mocked(apiFetch).mock.calls[0][1]?.body)).draft).toBeNull();
  send("Then brainstorm.",true);
  await screen.findByText("Answer 2");
  expect(read).toHaveBeenCalledOnce();
});

it.each([" atlas ", "  ", "map\nroom", "x".repeat(129)])("keeps malformed registration %s from blocking intake", async instance => {
  const registration = registerWorkspace("local",world,instance);
  const key = registration.origin.instance;
  if (instance.trim() === "atlas") expect(key).toBe("atlas");
  else expect(key).toMatch(/^[a-f0-9-]{36}$/);
  expect(registration.draftKey).toBe("workspace:" + key);
  render(host(registration));
  send("A bridge appears.");
  expect(await screen.findByText("Answer 1")).toBeVisible();
  expect(post.mock.calls[0][0].surface.instance_id).toBe(key);
});

it("carries an idea and correction between an empty workspace and Prep",async () => {
  const atlas = registerWorkspace("local",world,"atlas");
  const view = render(host(atlas));
  send("A tower walks.",true);
  await screen.findByText("Answer 1");
  view.rerender(host("plan"));
  send("Make it float.");
  await screen.findByText("Answer 2");
  view.rerender(host(atlas));
  send("Where will it land?");
  await screen.findByText("Answer 3");
  expect(post.mock.calls.map(([request]) => request.surface.surface_id)).toEqual(["workspace","plan","workspace"]);
  for (const [request,,,,draft] of post.mock.calls.filter(([r]) => r.surface.surface_id === "workspace")) {
    expect(request.surface.instance_id).toBe("atlas");
    expect(request.primary_work).toBeNull();
    expect(request.conversation_baseline.expected_active_conversation_id).toBe(id);
    expect(draft).toBeUndefined();
  }
  expect(screen.getByText("A tower walks.")).toBeVisible();
  expect(screen.getByText("Make it float.")).toBeVisible();
});

it.each(["plan","workspace"] as const)("resumes a lost %s acknowledgment by exact lookup after remount without replay", async surface => {
  post.mockImplementationOnce(() => new Promise(()=>{}));
  const view = render(host(surface === "workspace" ? registerWorkspace("local",world,"atlas") : surface));
  send("Recover this.");
  await waitFor(() => expect(post).toHaveBeenCalledOnce());
  const reply = response(post.mock.calls[0][0],1);
  view.unmount();
  expect(post.mock.calls[0][1].aborted).toBe(true);
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"found",saved_turn:reply.saved_turn});
  history.mockImplementation(async () => payload({...page,messages:[{
    turn_id:reply.saved_turn.turn_id,sequence:1,user_text:"Recover this.",assistant_text:null,
    status:"running",revision:1,idempotency_key:reply.saved_turn.idempotency_key,provenance:reply.saved_turn.provenance,
    citation_preview:null,authored_references:null,reply_object:null,
  }]}));
  render(host("play"));
  fireEvent.click(await screen.findByRole("button",{name:"Check reply"}));
  await screen.findByText("Answer 1");
  expect(screen.getAllByText("Recover this.")).toHaveLength(1);
  expect(post).toHaveBeenCalledOnce();
  expect(getWorldTurnOutcome).toHaveBeenCalledOnce();
  send("Keep going.",true);
  await screen.findByText("Answer 2");
  expect(post.mock.calls[1][0].conversation_baseline.observed_reply_id).toBe(reply.saved_turn.turn_id);
});

function saved(status:string,assistant_text:unknown = null) {
  return {turn_id:crypto.randomUUID(),sequence:1,status,revision:1,idempotency_key:crypto.randomUUID(),
    provenance:{world_id:world,surface_id:"plan",surface_instance_id:"prep",
      surface_resolution:"resolved",primary_work:{resolution:"absent"}},
    user_text:"Where does it land?",assistant_text,reply_object:null,citation_preview:null,authored_references:null};
}

it("accepts a question through malformed history and resumes after a valid read",async () => {
  history.mockImplementation(async () => payload({...page,messages:[saved("completed",{invalid:true})]}));
  render(host("plan"));
  await act(async () => {});
  send("Give me a twist.");
  expect(post).not.toHaveBeenCalled();
  history.mockImplementation(async () => payload(page));
  fireEvent.focus(window);
  await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
});

const vacant={...page,conversation_state:"absent",active_conversation_id:null,conversation_id:null};
const vacantSelection={schema:"dmb_active_conversation_selection_v1",world_id:world,
  active_conversation_id:null,pointer_revision:vacant.pointer_revision,next_turn_sequence:1};

it.each([false,true])("releases the next send to the unchanged empty destination without replaying the first (Enter %s)",async enter=>{
  let confirm!:()=>void;
  const selection=new Promise<void>(resolve=>{confirm=resolve;});
  const check=vi.fn(async()=>{
    await selection;
    return payload(vacantSelection);
  });
  history.mockImplementation(async url=>String(url).includes("view=selection") ? check() : payload(vacant));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  post.mockRejectedValueOnce(new Error("Gateway unavailable"));
  const view=render(host("build"));
  send("Which road?",enter);
  await screen.findByRole("button",{name:"Check reply"});
  view.rerender(host("plan"));
  send("Describe the crossing.",!enter);
  view.rerender(host("play"));
  fireEvent.focus(window);
  await waitFor(()=>expect(check).toHaveBeenCalledOnce());
  expect(post).toHaveBeenCalledOnce();
  await act(async()=>confirm());
  await screen.findByText("Answer 2");
  send("What can the party do?",enter);
  await screen.findByText("Answer 3");
  expect(post.mock.calls.map(([r])=>[r.surface.surface_id,r.conversation_baseline.expected_active_conversation_id]))
    .toEqual([["build",null],["plan",null],["play",id]]);
  expect(new Set(post.mock.calls.map(([r])=>r.turn_id)).size).toBe(3);
  expect(screen.getAllByText("Which road?")).toHaveLength(1);
  expect(screen.getByRole("button",{name:"Check reply"})).toBeEnabled();
});

it.each(["peer","revision","unavailable","retired"])("does not release a first follow-up on %s",async reason=>{
  let confirm!:()=>void;
  const selection=new Promise<void>(resolve=>{confirm=resolve;});
  const check=vi.fn(async()=>{
    await selection;
    if(reason==="unavailable") throw new Error("Access lost");
    return payload({...vacantSelection,active_conversation_id:reason==="peer"?id:null,
      pointer_revision:reason==="revision" ? vacant.pointer_revision+2 : vacant.pointer_revision});
  });
  history.mockImplementation(async url=>String(url).includes("view=selection") ? check() : payload(vacant));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  post.mockRejectedValueOnce(new Error("No response"));
  const view=render(host("plan"));
  send("Start here.");
  await screen.findByRole("button",{name:"Check reply"});
  send("Keep this in the original conversation.",true);
  fireEvent.focus(window);
  await waitFor(()=>expect(check).toHaveBeenCalledOnce());
  if(reason==="retired") view.unmount();
  await act(async()=>confirm());
  expect(post).toHaveBeenCalledOnce();
  if(reason!=="retired") expect(screen.getByRole("button",{name:"Cancel send"})).toBeEnabled();
});

it.each(["reserved","other key","advanced","populated","peer"])("checks a first-send reservation before following up (%s)",async mode=>{
  const lookup=vi.fn((_url:string)=>{
    const key=post.mock.calls[0][0].turn_id;
    return payload({...vacantSelection,active_conversation_id:id,
      pointer_revision:mode==="advanced"?6:4,next_turn_sequence:mode==="populated"?2:1,
      ...(mode!=="peer" && {reserved_by:mode==="other key"?crypto.randomUUID():key})});
  });
  history.mockImplementation(async url=>String(url).includes("view=selection") ? lookup(String(url)) : payload(vacant));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  post.mockRejectedValueOnce(new Error("Connection lost after thread creation"));
  const view=render(host("plan"));
  send("Is the bridge safe?");
  await screen.findByRole("button",{name:"Check reply"});
  view.rerender(host("play"));
  send("What about the river?",true);
  await act(async()=>{fireEvent.focus(window);});
  expect(lookup).toHaveBeenCalledOnce();
  const path=new URL(lookup.mock.calls[0][0],"https://buddy.test");
  expect(path.searchParams.get("first_turn_id")).toBe(post.mock.calls[0][0].turn_id);
  if (mode!=="reserved") {
    expect(post).toHaveBeenCalledOnce();
    expect(screen.getByRole("button",{name:"Cancel send"})).toBeEnabled();
    return;
  }
  await screen.findByText("Answer 2");
  expect(post).toHaveBeenCalledTimes(2);
  const request=post.mock.calls[1][0];
  expect(request.turn_id).not.toBe(post.mock.calls[0][0].turn_id);
  expect(request.conversation_baseline).toMatchObject({expected_pointer_revision:4,
    expected_active_conversation_id:id,observed_reply_id:null});
  expect(request.surface.surface_id).toBe("play");
  expect(screen.getByRole("button",{name:"Check reply"})).toBeEnabled();
});

it("recovers a delayed first winner when a distinct send loses the empty pointer race",async()=>{
  let winner:ReturnType<typeof response>|undefined;
  history.mockImplementation(async url=>payload(String(url).includes("view=selection")
    ? (winner ? {...vacantSelection,active_conversation_id:id,pointer_revision:4,next_turn_sequence:2} : vacantSelection)
    : vacant));
  vi.mocked(getWorldTurnOutcome).mockImplementation(async (_world,key)=>
    winner && key===winner.turn_id ? {status:"found",saved_turn:winner.saved_turn} : {status:"unseen"});
  post.mockRejectedValueOnce(new Error("Connection lost")).mockImplementationOnce(async()=>{
    winner=response(post.mock.calls[0][0],1);
    throw new Error("conversation_changed");
  });
  const view=render(host("build"));
  send("Was the road flooded?");
  await screen.findByRole("button",{name:"Check reply"});
  view.rerender(host("plan"));
  send("What about the bridge?",true);
  fireEvent.focus(window);
  await waitFor(()=>expect(post).toHaveBeenCalledTimes(2));
  fireEvent.focus(window);
  await screen.findByText("Answer 1");
  view.rerender(host("play"));
  send("What can they do?");
  await screen.findByText("Answer 3");
  expect(post.mock.calls.map(([r])=>r.conversation_baseline.expected_active_conversation_id)).toEqual([null,null,id]);
  expect(post.mock.calls[2][0].conversation_baseline.expected_pointer_revision).toBe(4);
  expect(new Set(post.mock.calls.map(([r])=>r.turn_id)).size).toBe(3);
  expect(screen.getAllByText("What about the bridge?")).toHaveLength(1);
  expect(screen.getByRole("button",{name:"Check reply"})).toBeEnabled();
});

it.each(["found","wrong code","wrong status","malformed"])("keeps exact recovery authoritative on a pointer error (%s)",async mode=>{
  const error=new LiveApiError("Changed",mode==="wrong status"?503:409,
    {code:mode==="wrong code"?"turn_idempotency_conflict":"conversation_changed"});
  post.mockRejectedValueOnce(error);
  vi.mocked(getWorldTurnOutcome).mockImplementation(async()=>{
    if (mode==="found") return {status:"found",saved_turn:response(post.mock.calls[0][0],1).saved_turn};
    if (mode==="malformed") return {status:"unseen",saved_turn:{}};
    return {status:"unseen"};
  });
  render(host("plan"));
  send("A locked gate.");
  if (mode==="found") await screen.findByText("Answer 1");
  else await screen.findByText("Check reply");
  expect(screen.queryByText(/before this message could be sent|kept your unsent/)).toBeNull();
  expect(post).toHaveBeenCalledOnce();
});

it("keeps an ambiguous first outcome pending without using a contradictory unseen response",async()=>{
  history.mockImplementation(async url=>payload(String(url).includes("view=selection") ? vacantSelection : vacant));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen",saved_turn:{world_id:"other"}});
  post.mockRejectedValueOnce(new Error("No response"));
  render(host("build"));
  send("Do we know?");
  await screen.findByRole("button",{name:"Check reply"});
  send("What about the gate?");
  fireEvent.focus(window);
  await screen.findByText("Buddy couldn’t check the saved reply.");
  expect(post).toHaveBeenCalledOnce();
  expect(screen.getByRole("button",{name:"Cancel send"})).toBeEnabled();
});

it("recovers a first assignment after reload without either transcript projection",async()=>{
  let assigned=false;
  history.mockImplementation(async url=>{
    if (!String(url).includes("view=selection")) throw new Error("History unavailable");
    return payload({schema:"dmb_active_conversation_selection_v1",world_id:world,
      active_conversation_id:assigned ? id : null,pointer_revision:assigned ? 4 : 3,next_turn_sequence:assigned ? 2 : 1});
  });
  post.mockImplementationOnce(()=>new Promise(()=>{}));
  const view=render(host("plan"));
  send("The house floats.");
  await waitFor(()=>expect(post).toHaveBeenCalledOnce());
  const reply=response(post.mock.calls[0][0],1);
  view.unmount();
  render(host("play"));
  send("What can the crew try?",true);
  const check=await screen.findByRole("button",{name:"Check reply"});
  expect(post).toHaveBeenCalledOnce();
  assigned=true;
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"found",saved_turn:reply.saved_turn});
  fireEvent.click(check);
  await screen.findByText("Answer 2");
  expect(screen.getAllByText("The house floats.")).toHaveLength(1);
  expect(post).toHaveBeenCalledTimes(2);
  expect(post.mock.calls[1][0].conversation_baseline).toMatchObject({
    expected_active_conversation_id:id,expected_pointer_revision:4,
  });
});

it("observes a running saved turn without local storage or a second send",async () => {
  const item = saved("running");
  const denied = vi.spyOn(Storage.prototype,"getItem").mockImplementation(() => { throw new Error("denied"); });
  try {
    history.mockImplementation(async () => payload({...page,messages:[item]}));
    render(host("play"));
    expect(await screen.findByText("Checking for a saved reply…")).toBeVisible();
    const done = {...item,status:"completed",revision:2,assistant_text:"On the moon."};
    history.mockImplementation(async () => payload({...page,pointer_revision:4,messages:[done]}));
    await act(async () => {fireEvent.focus(window);});
    expect(screen.queryByText("On the moon.")).toBeNull();
    history.mockImplementation(async () => payload({...page,messages:[done]}));
    fireEvent.focus(window);
    expect(await screen.findByText("On the moon.")).toBeVisible();
    expect(post).not.toHaveBeenCalled();
  } finally { denied.mockRestore(); }
});

it.each([["failed","Buddy couldn’t finish this reply."],["interrupted","Buddy’s reply was interrupted."]])(
  "shows the saved %s outcome",async (status,copy) => {
    history.mockImplementation(async () => payload({...page,messages:[saved(status)]}));
    render(host("build"));
    expect(await screen.findByText(copy)).toBeVisible();
    expect(screen.getByRole("textbox")).toBeEnabled();
  });

it.each([["failed","Buddy couldn’t finish this reply."],["interrupted","Buddy’s reply was interrupted."]])(
  "keeps %s history over an earlier running receipt",async (status,copy) => {
    post.mockImplementationOnce(() => new Promise(()=>{}));
    const view = render(host("plan"));
    send("Where does it land?");
    await waitFor(() => expect(post).toHaveBeenCalledOnce());
    const receipt = response(post.mock.calls[0][0],1).saved_turn;
    view.unmount();
    vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"found",
      saved_turn:{...receipt,status:"running",assistant_text:null}});
    history.mockImplementation(async () => payload({...page,messages:[{...saved(status),
      turn_id:receipt.turn_id,revision:3,idempotency_key:receipt.idempotency_key,provenance:receipt.provenance}]}));
    render(host("play"));
    fireEvent.click(await screen.findByRole("button",{name:"Check reply"}));
    await waitFor(() => expect(getWorldTurnOutcome).toHaveBeenCalledOnce());
    expect(screen.getByText(copy)).toBeVisible();
    expect(screen.getAllByText("Where does it land?")).toHaveLength(1);
  });

const nextId = "f17a2207-01bb-4c8b-baa8-82082e69a90d";
const nextPage = {...page,conversation_id:nextId,active_conversation_id:nextId,pointer_revision:4};
const created = {schema:"dmb_agent_new_conversation_response_v1",world_id:world,conversation_id:nextId,
  active_conversation_id:nextId,pointer_revision:4} as const;
const create = vi.mocked(postWorldAgentNewConversation);
const status = vi.mocked(getWorldAgentNewConversationStatus);
async function ready() {
  const button = screen.getByRole("button",{name:"New conversation"});
  await waitFor(() => expect(button).toBeEnabled());
  return button;
}

it("rechecks a paused destination without repeating New or sending to a different thread",async()=>{
  render(host("play"));
  const button=await ready();
  create.mockResolvedValue(created);
  serveHistory(page); // New succeeds, but history keeps reporting the previous thread.
  vi.useFakeTimers();
  try {
    fireEvent.click(button);
    send("The bridge is gone.");
    await act(async()=>{await vi.advanceTimersByTimeAsync(180_000);});
    expect(screen.getByRole("button",{name:"Check conversation"})).toBeEnabled();
    expect(create).toHaveBeenCalledOnce();
    history.mockClear();
    send("A raft is tied up nearby.",true);
    await act(async()=>{await vi.advanceTimersByTimeAsync(1);});
    expect(history).toHaveBeenCalledOnce();
    expect(post).not.toHaveBeenCalled();
    serveHistory(nextPage);
    await act(async()=>{await vi.advanceTimersByTimeAsync(800);});
    expect(create).toHaveBeenCalledOnce();
    expect(post).toHaveBeenCalledTimes(2);
    for (const [request] of post.mock.calls) {
      expect(request.conversation_baseline).toMatchObject({expected_active_conversation_id:nextId,expected_pointer_revision:4});
    }
  } finally {vi.useRealTimers();}
});

it.each([true,false])("refreshes a stale tab only for explicit New conversation (lost response %s)",async lost=>{
  const peer=crypto.randomUUID();
  const after={...nextPage,pointer_revision:6};
  let release!:()=>void;
  const pending=new Promise<void>(resolve=>{release=resolve;});
  render(host("plan"));
  const button=await ready();
  expect(history.mock.calls.some(([url])=>String(url).includes("view=selection"))).toBe(false);
  history.mockImplementation(async url=>{
    if (!String(url).includes("view=selection")) return payload(after);
    await pending;
    return payload({...vacantSelection,active_conversation_id:peer,pointer_revision:5});
  });
  create.mockImplementation(async(_,request)=>{
    if (request.expected_pointer_revision!==5 || request.expected_active_conversation_id!==peer)
      throw new Error("Rejected stale creation");
    if (lost) throw new Error("Dropped receipt");
    return {...created,pointer_revision:6};
  });
  status.mockImplementation(async (_,request)=>({
    schema:"dmb_agent_new_conversation_status_v1",world_id:world,command_kind:"new",
    command_id:request.command_id,expected_pointer_revision:5,expected_active_conversation_id:peer,
    request_fingerprint:await newConversationRequestFingerprint(world,request),status:"confirmed",
    receipt:{schema:"dmb_agent_new_conversation_receipt_v1",conversation_id:nextId,active_conversation_id:nextId,
      pointer_revision:6,recorded_at:"2026-12-19T00:00:00Z"},
  }));
  fireEvent.click(button);
  send("A different story.");
  expect(create).not.toHaveBeenCalled();
  expect(post).not.toHaveBeenCalled();
  await act(async()=>release());
  await screen.findByText("Answer 1");
  expect(create).toHaveBeenCalledOnce();
  expect(create.mock.calls[0][1]).toMatchObject({expected_pointer_revision:5,expected_active_conversation_id:peer});
  expect(status).toHaveBeenCalledTimes(lost ? 1 : 0);
  expect(post).toHaveBeenCalledOnce();
  expect(post.mock.calls[0][0].conversation_baseline).toMatchObject({
    expected_pointer_revision:6,expected_active_conversation_id:nextId});
});

it.each([401,403,503])("honors access decisions during a New conversation read (%i)",async code=>{
  render(host("build"));
  const button=await ready();
  create.mockResolvedValue(created);
  history.mockImplementation(async url=>String(url).includes("view=selection")
    ? {...payload(null),response:Response.json({},{status:code})}
    : payload(nextPage));
  fireEvent.click(button);
  send("For the new story.");
  if (code===503) {
    await screen.findByText("Answer 1");
    expect(create).toHaveBeenCalledOnce();
    expect(create.mock.calls[0][1]).toMatchObject({expected_pointer_revision:3,expected_active_conversation_id:id});
  } else {
    await screen.findByText(/couldn’t confirm the switch/);
    fireEvent.focus(window);
    await act(async()=>{});
    expect(create).not.toHaveBeenCalled();
    expect(post).not.toHaveBeenCalled();
    expect(screen.getByText("For the new story.")).toBeVisible();
  }
});

it.each([{world_id:"foreign"},{pointer_revision:2},{active_conversation_id:nextId}])(
  "refuses a mismatched selection before creating a thread %j",async mismatch=>{
    render(host("play"));
    const button=await ready();
    history.mockImplementation(async()=>payload({...vacantSelection,active_conversation_id:id,...mismatch}));
    fireEvent.click(button);
    send("Do not move this question.");
    await screen.findByText(/couldn’t confirm the switch/);
    expect(create).not.toHaveBeenCalled();
    expect(post).not.toHaveBeenCalled();
  });

it.each([401,403])("honors %i headers before a stalled error body during New conversation",async code=>{
  render(host("plan"));
  const button=await ready();
  const denied=Response.json({},{status:code});
  const body=vi.spyOn(denied,"json").mockImplementation(()=>new Promise(()=>{}));
  history.mockImplementation(async()=>({...payload(null),response:denied}));
  create.mockResolvedValue(created);
  vi.useFakeTimers();
  try {
    fireEvent.click(button);
    send("Only for my World.");
    await act(async()=>{await vi.advanceTimersByTimeAsync(1600);});
    expect(create).not.toHaveBeenCalled();
    expect(post).not.toHaveBeenCalled();
    expect(body).not.toHaveBeenCalled();
    expect(screen.getByText("Only for my World.")).toBeVisible();
  } finally {
    vi.useRealTimers();
  }
});

it("keeps text local when a stalled selection expires and ignores a late response",async()=>{
  render(host("plan"));
  const button=await ready();
  let release!:()=>void;
  const pending=new Promise<void>(resolve=>{release=resolve;});
  history.mockImplementation(async url=>{
    if(!String(url).includes("view=selection")) return payload(nextPage);
    await pending;
    return payload({...vacantSelection,pointer_revision:8});
  });
  create.mockResolvedValue(created);
  vi.useFakeTimers();
  try {
    fireEvent.click(button);
    send("Who tends the garden?");
    await act(async()=>{await vi.advanceTimersByTimeAsync(10_001);});
    await act(async()=>release());
    expect(create).not.toHaveBeenCalled();
    expect(post).not.toHaveBeenCalled();
    expect(screen.getByText("Who tends the garden?")).toBeVisible();
    expect(screen.getByRole("textbox")).toBeEnabled();
  } finally {
    vi.useRealTimers();
  }
});

it("retires a pending New conversation read with the account",async()=>{
  let release!:()=>void;
  const pending=new Promise<void>(resolve=>{release=resolve;});
  const view=render(host("build"));
  const button=await ready();
  create.mockResolvedValue(created);
  history.mockImplementation(async()=>{await pending;return payload(vacantSelection);});
  fireEvent.click(button);
  send("Only for this account.");
  view.unmount();
  await act(async()=>release());
  expect(create).not.toHaveBeenCalled();
  expect(post).not.toHaveBeenCalled();
});

it.each(["plan","atlas"] as const)("queues intake during New conversation on %s until the intended pointer is verified",async surface => {
  let accept!:()=>void;
  create.mockImplementation(() => new Promise(resolve => {accept = () => resolve(created);}));
  const view = render(host(surface === "plan" ? surface : registerWorkspace("local",world,"atlas")));
  fireEvent.click(await ready());
  send("A lighthouse disappears.",true);
  view.rerender(host("play"));
  send("Give me two witnesses.");
  expect(post).not.toHaveBeenCalled();
  serveHistory(nextPage);
  await waitFor(()=>expect(create).toHaveBeenCalledOnce());
  await act(async () => accept());
  await screen.findByText("Answer 2");
  expect(create).toHaveBeenCalledOnce();
  expect(post).toHaveBeenCalledTimes(2);
  for (const [request] of post.mock.calls)
    expect(request.conversation_baseline).toMatchObject({expected_active_conversation_id:nextId,expected_pointer_revision:4});
  expect(post.mock.calls[0][0].surface.surface_id).toBe(surface === "plan" ? "plan" : "workspace");
  expect(post.mock.calls[1][0].surface.surface_id).toBe("play");
});

it("checks a lost creation acknowledgment without creating a second conversation",async () => {
  create.mockRejectedValue(new Error("lost"));
  status.mockImplementation(async (_,request) => ({
    schema:"dmb_agent_new_conversation_status_v1",world_id:world,command_kind:"new",
    command_id:request.command_id,expected_pointer_revision:3,expected_active_conversation_id:id,
    request_fingerprint:await newConversationRequestFingerprint(world,request),status:"confirmed",
    receipt:{schema:"dmb_agent_new_conversation_receipt_v1",conversation_id:nextId,active_conversation_id:nextId,
      pointer_revision:4,recorded_at:"2026-12-19T00:00:00Z"},
  }));
  render(host("build"));
  const button = await ready();
  serveHistory(nextPage);
  fireEvent.click(button);
  send("Will they remember?");
  await screen.findByText("Answer 1");
  expect(create).toHaveBeenCalledOnce();
  expect(status).toHaveBeenCalledWith(world,create.mock.calls[0][1]);
  expect(post.mock.calls[0][0].conversation_baseline.expected_active_conversation_id).toBe(nextId);
});

it.each([{active_conversation_id:id,conversation_id:id},{pointer_revision:6}])(
  "does not send to a competing selection or silently retarget after a refresh %j",async mismatch => {
    create.mockResolvedValue(created);
    render(host("plan"));
    const button = await ready();
    serveHistory({...nextPage,...mismatch});
    fireEvent.click(button);
    send("Keep this here.");
    await screen.findByText(/couldn’t confirm the switch/);
    send("Still here?",true);
    await act(async () => {fireEvent.focus(window);});
    expect(post).not.toHaveBeenCalled();
    expect(screen.getByText("Keep this here.")).toBeVisible();
    expect(screen.getByRole("textbox")).toBeEnabled();
    expect(create).toHaveBeenCalledOnce();
  });

it.each(["archive","restore","delete","bulk","peer","busy","late","lost","late lost","lost with peer","not applied","stalled","stalled peer","stalled restore","bulk timeout"])(
  "binds the next send after library actions through the World session (%s)",async mode=>{
    const prototype=HTMLDialogElement.prototype;
    const previous=Object.getOwnPropertyDescriptor(prototype,"showModal");
    Object.defineProperty(prototype,"showModal",{configurable:true,value(this:HTMLDialogElement){this.open=true;}});
    onTestFinished(()=>{
      if (previous) Object.defineProperty(prototype,"showModal",previous);
      else Reflect.deleteProperty(prototype,"showModal");
    });
    const at="2026-12-01T00:00:00Z";
    const item=(key:string,status:string)=>({conversation_id:key,world_id:world,title:key===id?"Harbour":"Pier",
      status,name_revision:0,turn_count:0,created_at:at,updated_at:at});
    let revision=3,active:string|null=id;
    const commands:{command_id:string;conversation_id:string;expected_pointer_revision:number;expected_active_conversation_id:string|null}[]=[];
    let finish!:()=>void;
    const delayed=new Promise<void>(resolve=>{finish=resolve;});
    history.mockImplementation(async(url,init)=>{
      const path=String(url);
      if (path.includes("/active/messages")) {
        const current=mode.endsWith("peer") && revision>3 ? nextId : active;
        return payload(path.includes("view=selection")
          ? {...vacantSelection,active_conversation_id:current,pointer_revision:revision}
          : {...(current ? page : vacant),conversation_id:current,active_conversation_id:current,pointer_revision:revision});
      }
      if (init?.method==="POST") {
        const command=JSON.parse(String(init.body));
        commands.push(command);
        const operation=path.split("/").pop();
        if (mode==="delete" && commands.length===1) throw new TypeError("receipt lost");
        if (mode==="not applied") throw new TypeError("Request interrupted");
        if (mode==="stalled restore" || mode==="bulk timeout") await new Promise<never>(()=>{});
        if (mode.startsWith("late")) await delayed;
        if (command.conversation_id===active) active=null;
        if (mode.startsWith("stalled")) {
          revision++;
          await new Promise<never>(()=>{});
        }
        if (mode.includes("lost")) {
          revision++;
          throw new TypeError("Archive response lost");
        }
        return payload({world_id:world,command_id:command.command_id,command_kind:operation,
          conversation_id:command.conversation_id,active_conversation_id:active,pointer_revision:++revision,recorded_at:at});
      }
      if (path.includes("/messages?")) return payload({schema:"dmb_conversation_messages_v1",
        world_id:world,conversation_id:path.includes(nextId)?nextId:id,next_before_sequence:null,messages:[]});
      const trash=path.includes("status=trashed");
      return payload({schema:"dmb_conversation_library_v1",world_id:world,status:trash?"trashed":"recent",next_before:null,
        items:revision>3 ? [] : trash ? [item(nextId,"trashed")] : [item(id,"active"),item(nextId,"archived")]});
    });
    render(host(registerWorkspace("local",world,"atlas")));
    await ready();
    if (mode==="busy") {
      post.mockImplementationOnce(async r=>{await delayed;return response(r,1);});
      send("Still answering");
      await waitFor(()=>expect(post).toHaveBeenCalledOnce());
    }
    const button=(name:string)=>screen.getByRole("button",{name,exact:true});
    const composer=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
    fireEvent.change(composer(),{target:{value:"A thought to keep"}});
    fireEvent.click(button("Saved conversations"));
    await screen.findByText("No messages in this conversation yet.");
    if (mode.startsWith("bulk")) {
      for (const name of ["Select Pier","Select Harbour"]) fireEvent.click(screen.getByRole("checkbox",{name}));
      if (mode==="bulk timeout") {
        vi.useFakeTimers({toFake:["setTimeout","clearTimeout"]});
        try {
          fireEvent.click(button("Delete selected permanently"));
          await act(async()=>vi.advanceTimersByTimeAsync(10_001).then(()=>{}));
          expect(commands).toHaveLength(1);
          fireEvent.click(button("Retry unconfirmed action"));
          await act(async()=>vi.advanceTimersByTimeAsync(10_001).then(()=>{}));
          expect(commands).toEqual([commands[0],commands[0]]);
          fireEvent.click(button("Clear selection and refresh"));
        } finally { vi.useRealTimers(); }
      } else fireEvent.click(button("Delete selected permanently"));
    } else if (mode.endsWith("restore")) {
      fireEvent.click(button("Trash"));
      fireEvent.click(await screen.findByRole("button",{name:"Restore conversation"}));
    } else {
      fireEvent.click(screen.getByLabelText("Conversation actions"));
      if (mode==="busy") {
        expect(button("Archive conversation")).toBeDisabled();
        expect(button("Delete permanently")).toBeDisabled();
        fireEvent.click(button("Close conversations"));
        await act(async()=>finish());
        await screen.findByText("Answer 1");
        expect(commands).toHaveLength(0);
        expect(composer()).toHaveValue("A thought to keep");
        return;
      }
      fireEvent.click(button(mode==="delete"?"Delete permanently":"Archive conversation"));
    }
    if (!mode.startsWith("late") && !mode.startsWith("stalled") && mode!=="bulk timeout") {
      if (mode.includes("lost") || mode==="not applied") await screen.findByText(/couldn’t confirm this change/);
      else await screen.findByText(mode==="restore"?"Trash is empty.":"No recent conversations.");
    }
    fireEvent.click(button("Close conversations"));
    expect(composer()).toHaveValue("A thought to keep");
    send("What would the pilot notice?",true);
    if (mode.startsWith("late")) {
      expect(post).not.toHaveBeenCalled();
      await act(async()=>finish());
    }
    if (mode.endsWith("peer")) {
      await screen.findByText(/couldn’t confirm the switch/);
      expect(post).not.toHaveBeenCalled();
      expect(composer()).toBeEnabled();
      return;
    }
    await screen.findByText("Answer 1");
    expect(post).toHaveBeenCalledOnce();
    expect(post.mock.calls[0][0].conversation_baseline).toMatchObject({
      expected_pointer_revision:mode==="bulk"?5:["not applied","stalled restore","bulk timeout"].includes(mode)?3:4,
      expected_active_conversation_id:mode.endsWith("restore") || mode==="not applied" || mode==="bulk timeout"?id:null});
    expect(commands[0]).toMatchObject({expected_pointer_revision:3,expected_active_conversation_id:id,
      conversation_id:mode.endsWith("restore") || mode.startsWith("bulk")?nextId:id});
    if (mode==="bulk") expect(commands[1]).toMatchObject({expected_pointer_revision:4,conversation_id:id});
    if (mode==="delete") expect(commands[1]).toEqual(commands[0]);
    expect(commands).toHaveLength(["bulk","bulk timeout","delete"].includes(mode)?2:1);
  });

it("continues a saved thread through the mounted library even if its switch response is lost",async () => {
  const prototype = HTMLDialogElement.prototype;
  const previous = Object.getOwnPropertyDescriptor(prototype,"showModal");
  Object.defineProperty(prototype,"showModal",{configurable:true,value(this:HTMLDialogElement){this.open=true;}});
  try {
    const item = saved("completed","It landed at sea.");
    const {turn_id,sequence,status,user_text,assistant_text} = item;
    let reopened = false;
    const switches:unknown[] = [];
    history.mockImplementation(async (url,init) => {
      const path = String(url);
      if (path.includes("/active/messages")) return payload(reopened ? {...nextPage,messages:[item]} : page);
      if (path.includes("/resume")) {
        switches.push(JSON.parse(String(init?.body)));
        reopened = true;
        throw new Error("ack lost");
      }
      if (path.includes("/messages?")) return payload({schema:"dmb_conversation_messages_v1",
        world_id:world,conversation_id:nextId,next_before_sequence:null,
        messages:[{turn_id,sequence,status,user_text,assistant_text}]});
      return payload({schema:"dmb_conversation_library_v1",world_id:world,status:"recent",next_before:null,
        items:[{conversation_id:nextId,world_id:world,title:"Sea tower",status:"archived",name_revision:0,
          turn_count:1,created_at:"2026-12-01T00:00:00Z",updated_at:"2026-12-01T00:00:00Z"}]});
    });
    post.mockImplementationOnce(async r => response(r,2));
    render(host(registerWorkspace("local",world,"atlas")));
    await ready();
    fireEvent.click(screen.getByRole("button",{name:"Saved conversations"}));
    fireEvent.click(await screen.findByRole("button",{name:"Continue conversation"},{timeout:4000}));
    send("Who saw it?");
    await screen.findByText("Answer 2");
    expect(screen.getByText("It landed at sea.")).toBeVisible();
    expect(switches).toEqual([expect.objectContaining({conversation_id:nextId,
      expected_pointer_revision:3,expected_active_conversation_id:id})]);
    expect(post.mock.calls[0][0].conversation_baseline.expected_active_conversation_id).toBe(nextId);
  } finally {
    cleanup();
    if (previous) Object.defineProperty(prototype,"showModal",previous);
    else Reflect.deleteProperty(prototype,"showModal");
  }
});

it("keeps an earlier reply with its original thread during a switch",async () => {
  let finish!:()=>void;
  post.mockImplementationOnce(r => new Promise(resolve => {finish = () => resolve(response(r,1));}));
  create.mockResolvedValue(created);
  const view = render(host("build"));
  send("First thread.");
  await waitFor(() => expect(post).toHaveBeenCalledOnce());
  serveHistory(nextPage);
  fireEvent.click(await ready());
  send("New thread.",true);
  await screen.findByText("Answer 2");
  expect(post.mock.calls[0][1].aborted).toBe(false);
  await act(async () => finish());
  expect(screen.queryByText("Answer 1")).toBeNull();
  expect(screen.queryByText("First thread.")).toBeNull();
  expect(screen.getByText("New thread.")).toBeVisible();
  expect(post.mock.calls.map(([r]) => r.conversation_baseline.expected_active_conversation_id)).toEqual([id,nextId]);
  view.unmount();
});

it.each([true,false])("preserves the original lookup through a later refusal (paused %s)",async paused=>{
  const lookup=vi.mocked(getWorldTurnOutcome);
  lookup.mockResolvedValue({status:"unseen"});
  post.mockRejectedValueOnce(new Error("Lost response"))
    .mockRejectedValueOnce(new LiveApiError("Changed",409,{code:"conversation_changed"}));
  render(host("plan"));
  send("An uncertain earlier turn.");
  await screen.findByText("Check reply");
  const first=post.mock.calls[0][0].turn_id;
  const storageKey=Object.keys(localStorage).find(key=>key.endsWith(first))!;
  const bytes=localStorage.getItem(storageKey);
  expect(JSON.parse(bytes!)).toMatchObject({conversation:id,revision:3});
  if (paused) {
    const online=vi.spyOn(navigator,"onLine","get").mockReturnValue(false);
    try {
      fireEvent(window,new Event("offline"));
      await screen.findByText(/Checks paused/);
    } finally { online.mockRestore(); }
  }
  serveHistory(nextPage);
  send("Conflicting turn.");
  await screen.findByText(/Buddy kept your unsent text/);
  expect(localStorage.getItem(storageKey)).toBe(bytes);
  expect(screen.queryByText("An uncertain earlier turn.")).toBeNull();
  send("Who is approaching?",true);
  await screen.findByText("Answer 3");
  expect(post.mock.calls.map(([r])=>r.conversation_baseline.expected_active_conversation_id)).toEqual([id,id,nextId]);
  expect(lookup.mock.calls.every(([,key,original])=>key!==first || original===id)).toBe(true);
});

it("a confirmed refusal can retire displaced active history without copying a running turn",async()=>{
  const running=saved("running");
  serveHistory({...page,messages:[running]});
  render(host("plan"));
  await screen.findByText("Checking for a saved reply…");
  serveHistory(nextPage);
  post.mockRejectedValueOnce(new LiveApiError("Changed",409,{code:"conversation_changed"}));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  send("A late thought.");
  await screen.findByText(/Buddy kept your unsent text/);
  expect(screen.queryByText(running.user_text)).toBeNull();
  send("A new question.",true);
  await screen.findByText("Answer 2");
  expect(post.mock.calls.map(([r])=>r.conversation_baseline.expected_active_conversation_id)).toEqual([id,nextId]);
  expect(post.mock.calls[1][0].conversation_baseline.observed_reply_id).toBeNull();
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
});

it("plays real retrieval on its own turn and makes the first reply text readable immediately",async()=>{
  render(host("plan"));
  await ready();
  let search!:()=>void, hop!:()=>void, prepare!:()=>void, write!:()=>void, finish!:()=>void;
  post.mockImplementationOnce((request,_signal,_scope,reply,_draft,retrieval)=>new Promise(resolve=>{
    search=()=>retrieval!([{sequence:1,stage:"native_retrieval"}]);
    hop=()=>retrieval!([{sequence:2,stage:"hop",from_id:"gate",to_id:"tower",from_label:"North Gate",to_label:"Watchtower"}]);
    prepare=()=>reply!({kind:"context_ready"});
    write=()=>reply!({kind:"text",sequence:1,text:"Answer starts here."});
    finish=()=>resolve(response(request,1));
  }));
  send("What is beside the North Gate?");
  await screen.findByText("Getting things ready…");
  expect(screen.queryByText("Retrieval trail")).toBeNull();
  await act(async()=>search());
  expect(await screen.findByText("Searching the World Graph…")).toBeVisible();
  await act(async()=>hop());
  await screen.findByRole("button",{name:"Watchtower"});
  expect(screen.getByText("Hop 1")).toBeVisible();
  await act(async()=>prepare());
  expect(screen.getByText("Preparing a reply…")).toBeVisible();

  const trail = screen.getByText("Retrieval trail");
  const watchtower = screen.getByRole("button",{name:"Watchtower"});
  fireEvent.focus(watchtower);
  await act(async()=>write());
  expect(screen.getByText("Answer starts here.")).toBeVisible();
  expect(trail.parentElement).toHaveAttribute("open");

  fireEvent.blur(watchtower,{relatedTarget:trail});
  fireEvent.focus(trail);
  expect(trail.parentElement).toHaveAttribute("open");
  fireEvent.click(trail);
  expect(trail.parentElement).not.toHaveAttribute("open");
  fireEvent.focus(trail);
  expect(trail.parentElement).not.toHaveAttribute("open");
  fireEvent.click(trail);
  expect(await screen.findByRole("button",{name:"Watchtower"})).toBeVisible();
  await act(async()=>finish());
  expect(await screen.findByText("Answer 1")).toBeVisible();
  expect(screen.getByText("Retrieval trail")).toBe(trail);
  expect(screen.getByRole("button",{name:"Watchtower"})).toBeVisible();

  send("Say hello.",true);
  expect(await screen.findByText("Answer 2")).toBeVisible();
  expect(screen.getAllByText("Retrieval trail")).toHaveLength(1);
});

it.each([false,true])("restores an unsent World message without replay or overwriting a newer draft (reload %s)",async reload=>{
  const held="A thought held during the switch.  ";
  const newer="A newer unsent draft.";
  const view=render(host("plan"));
  await ready();
  let refuse!:()=>void;
  post.mockImplementationOnce(()=>new Promise((_,reject)=>{
    refuse=()=>reject(new LiveApiError("Changed",409,{code:"conversation_changed"}));
  }));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  history.mockImplementation(async url=>payload(String(url).includes("view=selection")
    ? {...vacantSelection,active_conversation_id:nextId,pointer_revision:4}
    : nextPage));
  fireEvent.change(screen.getByRole("textbox",{name:"Message DungeonBuddy"}),{target:{value:held}});
  fireEvent.click(screen.getByRole("button",{name:"Send message"}));
  await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
  fireEvent.change(screen.getByRole("textbox",{name:"Message DungeonBuddy"}),{target:{value:newer}});
  await act(async()=>refuse());
  // The newer draft pins the view. The rejected message still needs a
  // reload copy before React teardown or any later peer switch happens.
  await screen.findByText(/Unsent text from earlier conversations/);
  if (reload) {
    view.unmount();
    render(host("plan"));
    await ready();
  }
  const recovery=screen.getByText(/Unsent text from earlier conversations/);
  fireEvent.click(recovery);
  expect(recovery.parentElement?.querySelector("li > p")?.textContent).toBe(held);
  const composer=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  expect(composer).toHaveValue(newer);
  fireEvent.click(screen.getByRole("button",{name:"Use as draft"}));
  await waitFor(()=>expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled());
  const restored=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  expect(restored).toHaveValue(held);
  expect(screen.queryByText(/Unsent text from earlier conversations/)).toBeNull();
  expect(post).toHaveBeenCalledTimes(1);

  fireEvent.click(screen.getByRole("button",{name:"Send message"}));
  await screen.findByText("Answer 2");
  expect(post.mock.calls[1][0]).toMatchObject({message:held,
    conversation_baseline:{expected_active_conversation_id:nextId,expected_pointer_revision:4}});
  expect(restored).toHaveValue(newer);
});

it("retains a refusal arriving after an explicit thread switch without posting it again",async()=>{
  let refuse!:()=>void;
  post.mockImplementationOnce(()=>new Promise((_,reject)=>{
    refuse=()=>reject(new LiveApiError("Changed",409,{code:"conversation_changed"}));
  }));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  create.mockResolvedValue(created);
  render(host("play"));
  send("Old question.");
  await waitFor(()=>expect(post).toHaveBeenCalledOnce());
  serveHistory(nextPage);
  fireEvent.click(await ready());
  send("Fresh question.");
  await screen.findByText("Answer 2");
  await act(async()=>refuse());
  fireEvent.click(await screen.findByText(/Unsent text from earlier conversations/));
  expect(screen.getAllByText("Old question.")).toHaveLength(1);
  expect(screen.getByText("Answer 2")).toBeVisible();
  expect(post).toHaveBeenCalledTimes(2);
});

it("an earlier unanswered lookup cannot veto New conversation",async () => {
  post.mockRejectedValueOnce(new Error("lost"));
  vi.mocked(getWorldTurnOutcome).mockRejectedValue(new Error("offline"));
  create.mockResolvedValue(created);
  render(host("play"));
  send("Old question.");
  await screen.findByRole("button",{name:"Check reply"});
  serveHistory(nextPage);
  fireEvent.click(await ready());
  send("Fresh question.");
  await screen.findByText("Answer 2");
  expect(post).toHaveBeenCalledTimes(2);
  expect(screen.queryByText("Old question.")).toBeNull();
});

it("retains a queued follow-up locally instead of vetoing a thread change",async () => {
  post.mockImplementationOnce(() => new Promise(()=>{}));
  create.mockResolvedValue(created);
  render(host("play"));
  send("Waiting for this.");
  await waitFor(() => expect(post).toHaveBeenCalledOnce());
  send("Intended for the old thread.");
  serveHistory(nextPage);
  fireEvent.click(await ready());
  send("Fresh question.");
  await screen.findByText("Answer 2");
  fireEvent.click(screen.getByText(/Unsent text from earlier conversations/));
  expect(screen.getByText("Intended for the old thread.")).toBeVisible();
  expect(post.mock.calls.map(([r])=>r.message)).toEqual(["Waiting for this.","Fresh question."]);
});

it("keeps unsent text in memory through a verified switch when storage fails",async () => {
  const denied = vi.spyOn(Storage.prototype,"setItem").mockImplementation(()=>{throw new Error("denied");});
  try {
    create.mockResolvedValue(created);
    render(host("plan"));
    const button = await ready();
    fireEvent.change(screen.getByRole("textbox"),{target:{value:"Still drafting."}});
    serveHistory(nextPage);
    fireEvent.click(button);
    await ready();
    expect(screen.getByRole("textbox")).toHaveValue("Still drafting.");
  } finally {denied.mockRestore();}
});

it("never imports a failed switch's messages or draft into the active composer",async () => {
  create.mockRejectedValue(new Error("lost"));
  status.mockRejectedValue(new Error("missing"));
  render(host("build"));
  fireEvent.click(await ready());
  send("For the new thread.");
  fireEvent.change(screen.getByRole("textbox"),{target:{value:"Not for the previous thread."}});
  fireEvent.click(await screen.findByText("Show active conversation"));
  await ready();
  expect(screen.getByRole("textbox")).toHaveValue("");
  fireEvent.click(screen.getByText(/Unsent text from earlier conversations/));
  expect(screen.getByText("For the new thread.")).toBeVisible();
  expect(screen.getByText("Not for the previous thread.")).toBeVisible();
  expect(post).not.toHaveBeenCalled();
});

function paginated() {
  const current = {...saved("completed","The bell rings."),sequence:2};
  const first = {...saved("completed","The clock broke."),user_text:"Why is time frozen?"};
  const latest = {...page,messages:[current],next_before_sequence:2};
  const earlier = {...page,messages:[first]};
  let resolve!:(value:unknown)=>void;
  const waiting = new Promise<unknown>(ready=>{resolve=ready;});
  history.mockImplementation(async path => payload(String(path).includes("before_sequence=2") ? await waiting : latest));
  post.mockImplementationOnce(async request => response(request,3));
  render(host("plan"));
  return {current,first,earlier,resolve};
}
async function loadPrevious() {
  const button = await screen.findByRole("button",{name:"Load earlier messages"});
  fireEvent.click(button);
  return button;
}

it("prepends earlier turns once and keeps the latest reply as the follow-up anchor",async () => {
  const {earlier,resolve,current} = paginated();
  const button = await loadPrevious();
  expect(button).toBeDisabled();
  fireEvent.click(button);
  send("The clock strikes.",true);
  await screen.findByText("Answer 3");
  expect(post.mock.calls[0][0].conversation_baseline.observed_reply_id).toBe(current.turn_id);
  await act(async () => resolve(earlier));
  expect(screen.getAllByRole("listitem").map(item=>item.querySelector("p")?.textContent))
    .toEqual(["Why is time frozen?","Where does it land?","The clock strikes."]);
  expect(history.mock.calls.filter(([url])=>String(url).includes("before_sequence="))).toHaveLength(1);
  expect(screen.queryByText("Load earlier messages")).toBeNull();
  expect(screen.getByRole("textbox")).toHaveFocus();
});

it.each(["pointer","thread","duplicate","sequence"])("rejects an invalid earlier page (%s) and preserves intake",async mode => {
  const {first,current,earlier,resolve} = paginated();
  await loadPrevious();
  resolve(mode === "pointer" ? {...earlier,pointer_revision:5}
    : mode === "thread" ? {...earlier,conversation_id:nextId,active_conversation_id:nextId}
    : {...earlier,messages:[mode === "duplicate" ? {...first,turn_id:current.turn_id} : {...first,sequence:2}]});
  await screen.findByText(/couldn’t load earlier messages/);
  expect(screen.queryByText("The clock broke.")).toBeNull();
  send("What happens next?");
  await screen.findByText("Answer 3");
  history.mockImplementation(async () => payload(earlier));
  await loadPrevious();
  await screen.findByText("The clock broke.");
  expect(screen.getByText("Answer 3")).toBeVisible();
});

it("retires an older-page request on selection and ignores late results",async () => {
  const {earlier,resolve} = paginated();
  await loadPrevious();
  const request = history.mock.calls.at(-1)![1];
  create.mockResolvedValue(created);
  serveHistory(nextPage);
  fireEvent.click(await ready());
  await ready();
  expect(request?.signal?.aborted).toBe(true);
  await act(async () => resolve(earlier));
  expect(screen.queryByText("The clock broke.")).toBeNull();
  expect(screen.queryByText("The bell rings.")).toBeNull();
  expect(screen.queryByText(/couldn’t load earlier messages/)).toBeNull();
});

it("keeps the previous first message in place when older rows arrive",async () => {
  const {earlier,resolve} = paginated();
  await loadPrevious();
  const row = screen.getByRole("listitem");
  const viewport = row.parentElement!.parentElement!;
  vi.spyOn(row,"getBoundingClientRect").mockImplementation(() =>
    new DOMRect(0,row.previousElementSibling ? 240 : 40,200,50));
  await act(async () => resolve(earlier));
  expect(viewport.scrollTop).toBe(200);
});

function failedDiscussion(status="interrupted",surface="plan") {
  const row=saved(status);
  row.provenance.surface_id=surface;
  const context={world_id:world,conversation_id:id,turn_id:row.turn_id,revision:row.revision,
    root_id:row.turn_id,ordinal:0,predecessor_id:null,successor_id:null,eligible:true,reason:"ready"};
  const reads:string[]=[];
  history.mockImplementation(async path=>{
    if (!String(path).includes("/retry-context?")) return payload({...page,messages:[row]});
    reads.push(String(path));
    return payload({schema:"dmb_turn_retry_context_v1",world_id:world,conversation_id:id,
      turns:[{turn_id:row.turn_id,context}]});
  });
  return {row,context,reads};
}

it.each(["plan","build","play","workspace"])("retries a saved %s discussion once at its original instance",async surface=>{
  const {row,context,reads}=failedDiscussion("failed",surface);
  let release!:()=>void;
  const gate=new Promise<void>(resolve=>{release=resolve;});
  post.mockImplementationOnce(async request=>{
    await gate;
    const result=response(request,2);
    const edge={root_id:row.turn_id,ordinal:1,predecessor_id:row.turn_id,successor_id:null};
    const child={...context,...edge,turn_id:result.saved_turn.turn_id,revision:2,eligible:false,reason:"existing_result"};
    return {...result,saved_turn:{...result.saved_turn,retry_context:child,retry_lineage:edge}};
  });
  post.mockImplementationOnce(async request=>response(request,3));
  render(host("build"));
  const button=await screen.findByRole("button",{name:"Retry answer"});
  const input=screen.getByRole("textbox");
  fireEvent.change(input,{target:{value:"Next idea"}});
  fireEvent.click(button);
  fireEvent.click(button);
  await waitFor(()=>expect(post).toHaveBeenCalledOnce());
  const [request,,,,draft]=post.mock.calls[0];
  expect(request.surface).toEqual({surface_id:surface,instance_id:"prep"});
  expect(request.message).toBe(row.user_text);
  expect(request.conversation_baseline).toEqual({expected_active_conversation_id:id,expected_pointer_revision:3,
    observed_reply_id:null,retry_discussion:{turn_id:row.turn_id,revision:1}});
  expect(request.origin_work).toBeUndefined();
  expect(draft).toBeUndefined();
  expect(input).toHaveValue("Next idea");
  expect(input).toHaveFocus();
  expect(screen.getAllByText(row.user_text)).toHaveLength(1);
  send("What about rain?",true);
  await act(async()=>release());
  await screen.findByText("Answer 3");
  expect(screen.getByText("Previous attempts · 1")).toBeVisible();
  expect(screen.getAllByText(row.user_text)).toHaveLength(1);
  expect(post).toHaveBeenCalledTimes(2);
  expect(post.mock.calls[1][0].conversation_baseline.retry_discussion).toBeUndefined();
  expect(post.mock.calls[1][0].surface.surface_id).toBe("build");
  expect(reads).toHaveLength(1);
});

it.each(["unknown","revision","action","authoring"])("withholds %s retry without blocking a follow-up",async mode=>{
  const {row,context,reads}=failedDiscussion();
  if (mode==="unknown") Object.assign(context,{eligible:false,reason:"unknown_outcome"});
  if (mode==="revision") context.revision++;
  if (mode==="action") Object.assign(row.provenance,{capability_reply:true});
  if (mode==="authoring") Object.assign(row.provenance,{surface_id:"build",primary_work:{kind:"build"}});
  post.mockImplementationOnce(async request=>response(request,2));
  render(host("play"));
  await screen.findByText("Buddy’s reply was interrupted.");
  send("Could a dragon swim?");
  await screen.findByText("Answer 2");
  expect(reads).toHaveLength(["unknown","revision"].includes(mode)?1:0);
  expect(screen.queryByRole("button",{name:"Retry answer"})).toBeNull();
  expect(post).toHaveBeenCalledOnce();
});

it("retires a stale retry without pausing the next message or polling a refused key",async()=>{
  const {row}=failedDiscussion();
  post.mockRejectedValueOnce(new LiveApiError("Unavailable",409,{code:"discussion_retry_unavailable"}));
  render(host("plan"));
  fireEvent.click(await screen.findByRole("button",{name:"Retry answer"}));
  await screen.findByText("That reply is no longer available to retry.");
  expect(screen.getAllByText(row.user_text)).toHaveLength(1);
  expect(screen.queryByRole("button",{name:"Retry answer"})).toBeNull();
  send("Another question");
  await screen.findByText("Answer 2");
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
});

it("restores an unresolved retry for exact inspection only, including its original parent",async()=>{
  const {row,context}=failedDiscussion();
  post.mockImplementationOnce(()=>new Promise(()=>{}));
  const view=render(host("build"));
  fireEvent.click(await screen.findByRole("button",{name:"Retry answer"}));
  await waitFor(()=>expect(post).toHaveBeenCalledOnce());
  const request=post.mock.calls[0][0];
  const slot=Object.keys(localStorage).find(k=>k.endsWith(request.turn_id))!;
  const stored=localStorage.getItem(slot)!;
  expect(JSON.parse(stored).retry).toEqual({turn_id:row.turn_id,revision:row.revision});
  expect(stored).not.toContain(row.user_text);
  view.unmount();
  const receipt=response(request,2).saved_turn;
  const outcome=(parent:string)=>{
    const edge={root_id:parent,ordinal:1,predecessor_id:parent,successor_id:null};
    return {status:"found",saved_turn:{...receipt,retry_lineage:edge,
      retry_context:{...context,...edge,revision:2,turn_id:receipt.turn_id,eligible:false,reason:"existing_result"}}};
  };
  const lookup=vi.mocked(getWorldTurnOutcome);
  lookup.mockResolvedValue(outcome(crypto.randomUUID()));
  render(host("play"));
  fireEvent.click(await screen.findByRole("button",{name:"Check reply"}));
  await screen.findByText(/couldn’t check the saved reply/);
  expect(screen.queryByText("Answer 2")).toBeNull();
  expect(screen.queryByRole("button",{name:"Retry answer"})).toBeNull();
  expect(localStorage.getItem(slot)).toBe(stored);
  lookup.mockResolvedValue(outcome(row.turn_id));
  fireEvent.click(screen.getByRole("button",{name:"Check reply"}));
  await screen.findByText("Answer 2");
  expect(screen.getAllByText(row.user_text)).toHaveLength(1);
  expect(localStorage.getItem(slot)).toBeNull();
  expect(post).toHaveBeenCalledOnce();
});

it("switches after a refused retry without claiming to have kept unsent text",async()=>{
  const {row}=failedDiscussion();
  render(host("plan"));
  const retry=await screen.findByRole("button",{name:"Retry answer"});
  serveHistory(nextPage);
  post.mockRejectedValueOnce(new LiveApiError("Changed",409,{code:"conversation_changed"}));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  fireEvent.click(retry);
  await waitFor(()=>expect(screen.queryByText(row.user_text)).toBeNull());
  expect(screen.queryByText(/kept your unsent text|Unsent text from earlier/)).toBeNull();
  send("A fresh idea");
  await screen.findByText("Answer 2");
  expect(post.mock.calls.map(([r])=>r.conversation_baseline.expected_active_conversation_id)).toEqual([id,nextId]);
});

function retryHistory() {
  const seed=saved("failed");
  const provenance={...seed.provenance,surface_id:"build",primary_work:{kind:"build"}};
  const last={...saved("completed","It lands on the moon."),sequence:3,provenance};
  const root={...seed,provenance,retry_lineage:{root_id:seed.turn_id,ordinal:0,predecessor_id:null,successor_id:last.turn_id}};
  const latest={...last,retry_lineage:{root_id:seed.turn_id,ordinal:1,predecessor_id:seed.turn_id,successor_id:null}};
  const separate={...saved("completed","A second question."),sequence:2,provenance};
  const attempts={schema:"dmb_conversation_library_turns_v3",world_id:world,conversation_id:id,next_before_sequence:null,
    turns:[{turn_id:root.turn_id,sequence:1,status:root.status,user_text:root.user_text,assistant_text:null,reply_object:null,
      retry_context:{...root.retry_lineage,world_id:world,conversation_id:id,turn_id:root.turn_id,revision:1,
        eligible:false,reason:"retried"}}]};
  return {root,latest,separate,attempts};
}

it.each([false,true])("groups saved retries by explicit links in the shared transcript (split pages %s)",async split=>{
  const {root,latest,separate,attempts}=retryHistory();
  const reads:string[]=[];
  history.mockImplementation(async path=>{
    const url=String(path);
    if(url.includes("/retry-attempts?")) { reads.push(url); return payload(attempts); }
    if(url.includes("before_sequence=2")) return payload({...page,messages:[root]});
    return payload({...page,messages:split?[separate,latest]:[root,separate,latest],next_before_sequence:split?2:null});
  });
  render(host("play"));
  await screen.findByText("It lands on the moon.");
  if(split){
    await loadPrevious();
    await waitFor(()=>expect(screen.queryByRole("button",{name:"Load earlier messages"})).toBeNull());
  }
  expect(screen.getAllByText(root.user_text)).toHaveLength(2);
  expect(screen.getAllByRole("listitem").map(item=>item.dataset.conversationSequence)).toEqual(["2","3"]);
  expect(reads).toEqual([]);
  const summary=screen.getByText("Previous attempts · 1");
  expect(summary.closest("[data-conversation-reply]")).toBeNull();
  fireEvent.click(summary);
  await screen.findByText("Attempt 1 · failed");
  expect(reads).toEqual([`/api/live/agent/worlds/world/conversations/${id}/turns/${latest.turn_id}/retry-attempts?limit=50`]);
  expect(post).not.toHaveBeenCalled();
  post.mockImplementationOnce(async request=>response(request,4));
  send("What happens there?",true);
  await screen.findByText("Answer 4");
  expect(post.mock.calls[0][0].conversation_baseline.observed_reply_id).toBe(latest.turn_id);
});

it("retains an earlier request when its successor is outside the observed history",async()=>{
  const {root}=retryHistory();
  serveHistory({...page,messages:[root]});
  render(host("build"));
  expect(await screen.findByText(root.user_text)).toBeVisible();
  expect(screen.getByText("Buddy couldn’t finish this reply.")).toBeVisible();
  expect(screen.queryByText(/Previous attempts/)).toBeNull();
  expect(post).not.toHaveBeenCalled();
});

it("keeps the saved reply usable when earlier attempts belong to another conversation",async()=>{
  const {latest,attempts}=retryHistory();
  history.mockImplementation(async path=>payload(String(path).includes("/retry-attempts?")
    ? {...attempts,conversation_id:crypto.randomUUID()} : {...page,messages:[latest]}));
  render(host("plan"));
  fireEvent.click(await screen.findByText("Previous attempts · 1"));
  expect(await screen.findByRole("alert")).toHaveTextContent("couldn’t load previous attempts");
  expect(screen.queryByText("Attempt 1 · failed")).toBeNull();
  expect(screen.getByText("It lands on the moon.")).toBeVisible();
  expect(screen.getByRole("textbox")).toBeEnabled();
  expect(post).not.toHaveBeenCalled();
});

it("rejects contradictory retry links across page boundaries",async () => {
  const {earlier,first,current,resolve} = paginated();
  await loadPrevious();
  const invalid = {...first,provenance:{...first.provenance,surface_id:"build",primary_work:{kind:"build"}},
    retry_lineage:{root_id:first.turn_id,ordinal:0,predecessor_id:null,successor_id:current.turn_id}};
  resolve({...earlier,messages:[invalid]});
  await screen.findByText(/couldn’t load earlier messages/);
  expect(screen.queryByText("The clock broke.")).toBeNull();
});

it("keeps the latest answer readable on resize without moving a reader in scrollback", async () => {
  let resize: (() => void) | undefined;
  vi.stubGlobal("ResizeObserver", class {
    constructor(private notify: () => void) {}
    observe(node: Element) {
      if (node.getAttribute("aria-label") === "Message history") resize = this.notify;
    }
    disconnect() { if (resize === this.notify) resize = undefined; }
  });
  try {
    const view = render(host("build"));
    await ready();
    const viewport = screen.getByRole("region",{name:"Message history"});
    let height = 500;
    let top = 420;
    Object.defineProperties(viewport,{scrollHeight:{get:()=>height},clientHeight:{value:100}});
    send("Show the moon.");
    const text = await screen.findByText("Answer 1");
    // Resize follows the entire rendered reply, including multiline Markdown.
    const reply = text.closest<HTMLElement>("[data-conversation-reply]")!;
    vi.spyOn(reply,"getBoundingClientRect").mockImplementation(() =>
      new DOMRect(0,top - viewport.scrollTop,200,height - top));
    expect(viewport.scrollTop).toBe(400);
    expect(resize).toBeDefined();
    height = 900;
    top = 620;
    resize!();
    expect(viewport.scrollTop).toBe(620);
    // Programmatic scrolling to the first line of a tall reply still follows.
    fireEvent.scroll(viewport);
    top = 700;
    resize!();
    expect(viewport.scrollTop).toBe(700);
    fireEvent.scroll(viewport,{target:{scrollTop:50}});
    resize!();
    expect(viewport.scrollTop).toBe(50);
    fireEvent.scroll(viewport,{target:{scrollTop:800}});
    height = 1000;
    top = 940;
    resize!();
    expect(viewport.scrollTop).toBe(900);
    view.unmount();
    expect(resize).toBeUndefined();
  } finally { vi.unstubAllGlobals(); }
});

it("follows new replies until the reader scrolls back and resumes at the bottom",async () => {
  render(host("build"));
  await ready();
  const viewport = screen.getByRole("region",{name:"Message history"});
  let height = 400;
  Object.defineProperties(viewport,{scrollHeight:{get:()=>height},clientHeight:{value:100}});
  send("Show the moon.");
  await screen.findByText("Answer 1");
  expect(viewport.scrollTop).toBe(300);
  fireEvent.scroll(viewport,{target:{scrollTop:50}});
  height += 200;
  send("And the stars.");
  await screen.findByText("Answer 2");
  expect(viewport.scrollTop).toBe(50);
  fireEvent.scroll(viewport,{target:{scrollTop:500}});
  height += 200;
  send("And the sun.");
  await screen.findByText("Answer 3");
  expect(viewport.scrollTop).toBe(700);
});

it("does not make a historical reply the observed answer when the latest page has only failures",async () => {
  const failed = {...saved("failed"),sequence:2};
  const first = {...saved("completed","Older reply."),user_text:"Earlier question."};
  history.mockImplementation(async url => payload(String(url).includes("before_sequence=")
    ? {...page,messages:[first]} : {...page,messages:[failed],next_before_sequence:2}));
  post.mockImplementationOnce(async r => response(r,3));
  render(host("plan"));
  await loadPrevious();
  await screen.findByText("Older reply.");
  send("What next?");
  await screen.findByText("Answer 3");
  expect(post.mock.calls[0][0].conversation_baseline.observed_reply_id).toBeNull();
});

it("keeps recovering an older reply when a peer switches during pagination",async()=>{
  let hint!:()=>void;
  vi.stubGlobal("BroadcastChannel",class {
    set onmessage(fn:(event:{data:string})=>void) {hint=()=>fn({data:"refresh"});}
    close() {}
  });
  try {
    const {earlier,first,resolve}=paginated();
    await loadPrevious();
    history.mockClear();
    await act(async()=>hint());
    resolve({...earlier,messages:[{...first,status:"running",assistant_text:null}]});
    await screen.findByText("Checking for a saved reply…");
    await act(async()=>hint());
    expect(history.mock.calls.filter(([url])=>!String(url).includes("before_sequence="))).toHaveLength(0);
    history.mockImplementation(async url=>payload(String(url).includes("before_sequence=")
      ? {...earlier,messages:[{...first,revision:2}]} : page));
    fireEvent.focus(window);
    await screen.findByText("The clock broke.");
    await waitFor(()=>expect(history.mock.calls.some(([url])=>!String(url).includes("before_sequence="))).toBe(true));
    expect(post).not.toHaveBeenCalled();
  } finally {vi.unstubAllGlobals();}
});

it("refreshes unfinished earlier messages by their original identity without resending",async () => {
  const {earlier,first,resolve} = paginated();
  await loadPrevious();
  resolve({...earlier,messages:[{...first,status:"running",assistant_text:null}]});
  await screen.findByText("Checking for a saved reply…");
  history.mockImplementation(async () => payload({...earlier,messages:[{...first,revision:2}]}));
  fireEvent.focus(window);
  await screen.findByText("The clock broke.");
  expect(screen.getByText("The bell rings.")).toBeVisible();
  expect(post).not.toHaveBeenCalled();
});

it("keeps the exact recovered reply as the baseline after finding it again in scrollback",async () => {
  post.mockImplementationOnce(() => new Promise(()=>{}));
  const view = render(host("plan"));
  send("Find the tower.");
  await waitFor(() => expect(post).toHaveBeenCalledOnce());
  const receipt = response(post.mock.calls[0][0],1).saved_turn;
  view.unmount();
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"found",saved_turn:receipt});
  const first = {...saved("completed",receipt.assistant_text),user_text:receipt.user_text,revision:receipt.revision,
    turn_id:receipt.turn_id,idempotency_key:receipt.idempotency_key,provenance:receipt.provenance};
  history.mockImplementation(async url => payload(String(url).includes("before_sequence=")
    ? {...page,messages:[first]} : {...page,messages:[{...saved("failed"),sequence:2}],next_before_sequence:2}));
  render(host("play"));
  fireEvent.click(await screen.findByRole("button",{name:"Check reply"}));
  await screen.findByText("Answer 1");
  await loadPrevious();
  await waitFor(() => expect(screen.queryByText("Loading earlier messages…")).toBeNull());
  expect(screen.getAllByText("Answer 1")).toHaveLength(1);
  post.mockImplementationOnce(async r => response(r,3));
  send("What did we find?");
  await screen.findByText("Answer 3");
  expect(post.mock.calls[1][0].conversation_baseline.observed_reply_id).toBe(receipt.turn_id);
});

it("keeps an unseen restored key out of the transcript and recovers a late reply without reposting", async () => {
  post.mockImplementationOnce(() => new Promise(()=>{}));
  const first=render(host("build"));
  send("Recovered question");
  await waitFor(()=>expect(post).toHaveBeenCalledOnce());
  const reply=response(post.mock.calls[0][0],1);
  first.unmount();
  const lookup=vi.mocked(getWorldTurnOutcome);
  lookup.mockResolvedValue({status:"unseen"});
  render(host("build"));
  fireEvent.click(await screen.findByRole("button",{name:"Check reply"}));
  await waitFor(()=>expect(screen.queryByRole("button",{name:"Check reply"})).toBeNull());
  expect(screen.queryByText(/No saved reply yet/)).toBeNull();
  expect(document.querySelector('[data-conversation-state="local"]')).toBeNull();
  lookup.mockRejectedValue(new Error("offline"));
  fireEvent.focus(window);
  await screen.findByText("Buddy couldn’t check the saved reply.");
  lookup.mockResolvedValue({status:"found",saved_turn:reply.saved_turn});
  fireEvent.click(screen.getByRole("button",{name:"Check reply"}));

  await screen.findByText("Answer 1");
  expect(post).toHaveBeenCalledOnce();
  send("Next question");
  await screen.findByText("Answer 2");
  expect(post).toHaveBeenCalledTimes(2);
});

it("sends a frozen Build selection into the active World chat and opens its saved reply only on request", async () => {
  const editable = document.createElement("div");
  document.body.append(editable);
  const editor = new Editor({element:editable,extensions:[StarterKit],content:"<p>Before. Anchor <strong>phrase</strong>.</p><p>After.</p>"});
  onTestFinished(()=>{editor.destroy();editable.remove();});
  const passage={title:"Fixture page",text:"Anchor phrase"};
  editor.commands.setTextSelection({from:9,to:22});
  vi.spyOn(editor.view,"coordsAtPos").mockReturnValue({left:20,top:100,bottom:124,right:20});

  let finish!:()=>void;
  post.mockImplementationOnce(request=>new Promise(resolve=>{
    finish=()=>{
      const complete=response(request,1);
      complete.saved_turn.attachments.push({kind:"selected_passage",value:passage});
      resolve(complete);
    };
  }));

  render(<WorldRegistrationProvider worldId={world}><WorldConversationDock available reader={
    <BuildSelectionTools editor={editor} title={passage.title} world={world}/>
  }><Mounted surface={initial}/></WorldConversationDock></WorldRegistrationProvider>);
  fireEvent.keyDown(editor.view.dom,{key:"F10",shiftKey:true});
  fireEvent.click(screen.getByRole("menuitem",{name:"Chat about selection"}));
  expect(screen.getByLabelText("Attached selection")).toHaveTextContent(passage.text);
  editor.commands.setTextSelection(1);
  fireEvent.change(screen.getByRole("textbox",{name:"Chat about selection"}),{target:{value:"What happens next?"}});
  fireEvent.click(screen.getByRole("button",{name:"Send"}));

  await screen.findByText("Buddy is replying…");
  expect(screen.getByRole("button",{name:"Open conversation"})).toHaveAttribute("aria-expanded","false");
  expect(post.mock.calls[0][0]).toMatchObject({
    message:"What happens next?",primary_work:null,
    working_text:{title:passage.title,text:"",selection:passage.text,truncated:false},
    conversation_baseline:{expected_active_conversation_id:id},
  });
  await act(async ()=>finish());
  const ready=await screen.findByRole("button",{name:"Reply ready"});
  expect(screen.queryByRole("region",{name:"Message history"})).toBeNull();
  fireEvent.click(ready);
  expect(await screen.findByText("Answer 1")).toBeVisible();
  fireEvent.click(screen.getByText("Selected passage · Fixture page"));
  expect(screen.getByText(passage.text)).toBeVisible();
});

it.each(["confirmed","lost receipt","peer switched"] as const)(
  "deletes only the active conversation from its dock header (%s)",
  async mode=>{
    let active:string|null=id;
    let revision=3;
    const commands:{conversation_id:string;command_id:string;expected_pointer_revision:number;expected_active_conversation_id:string|null}[]=[];
    history.mockImplementation(async (url,init)=>{
      const path=String(url);
      if (path.includes("/active/messages")) return payload(path.includes("view=selection")
        ? {...vacantSelection,active_conversation_id:active,pointer_revision:revision}
        : {...(active ? page : vacant),conversation_id:active,active_conversation_id:active,pointer_revision:revision});
      if (!path.endsWith("/"+id+"/delete") || init?.method!=="POST") throw new Error("Unexpected history operation");
      const command=JSON.parse(String(init.body));
      commands.push(command);
      if (mode==="peer switched") {
        active=nextId;
        revision=4;
        return {response:Response.json({detail:"The active conversation changed."},{status:409})} as Awaited<ReturnType<typeof authenticatedApiFetch>>;
      }
      active=null;
      revision=4;
      if (mode==="lost receipt" && commands.length===1) throw new TypeError("Connection interrupted");
      return payload({world_id:world,command_id:command.command_id,command_kind:"delete",
        conversation_id:id,active_conversation_id:null,pointer_revision:4,recorded_at:"2026-12-01T00:00:00Z"});
    });
    render(<WorldRegistrationProvider worldId={world}><WorldConversationDock available reader={<div>Page</div>}>
      <Mounted surface={initial}/>
    </WorldConversationDock></WorldRegistrationProvider>);
    fireEvent.click(screen.getByRole("button",{name:"Open conversation"}));
    const remove=screen.getByRole("button",{name:"Delete active conversation permanently"});
    await waitFor(()=>expect(remove).toBeEnabled());
    const header=remove.closest("header");
    expect(header?.querySelector('[aria-label="New conversation"]')).not.toBeNull();
    expect(header?.querySelector('[aria-label="Saved conversations"]')).not.toBeNull();
    const composer=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
    fireEvent.change(composer(),{target:{value:"Keep this unsent thought."}});
    fireEvent.click(remove);
    if (mode==="peer switched") {
      await screen.findByText("The conversation changed. Refresh conversations before trying again.");
      expect(commands).toHaveLength(1);
      fireEvent.click(screen.getByRole("button",{name:"Refresh conversation"}));
      await waitFor(()=>expect(screen.getByRole("button",{name:"Delete active conversation permanently"})).toBeEnabled());
    } else {
      await waitFor(()=>{
        expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled();
        expect(screen.getByRole("button",{name:"Delete active conversation permanently"})).toBeDisabled();
      });
      expect(commands).toHaveLength(mode==="lost receipt" ? 2 : 1);
      if (mode==="lost receipt") expect(commands[1]).toEqual(commands[0]);
    }
    expect(commands[0]).toMatchObject({conversation_id:id,expected_pointer_revision:3,expected_active_conversation_id:id});
    expect(composer()).toHaveValue("Keep this unsent thought.");
    fireEvent.click(screen.getByRole("button",{name:"Send message"}));
    await screen.findByText("Answer 1");
    expect(post.mock.calls[0][0].conversation_baseline).toMatchObject({
      expected_active_conversation_id:mode==="peer switched" ? nextId : null,
      expected_pointer_revision:4,
    });
  },
);
