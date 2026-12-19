import {StrictMode} from "react";
import {act, cleanup, fireEvent, render, screen, waitFor} from "@testing-library/react";
import {afterEach, beforeEach, expect, it, vi} from "vitest";
import {WorldAgentConversation, WorldAgentConversationProvider, useDiscussionOrigin} from "./WorldAgentConversation";
import {registerWorkspace} from "./WorldConversationSession";
import type {DiscussionRequest} from "../api/buildConstructionStream";
import {apiFetch,getWorldTurnOutcome,authenticatedApiFetch} from "../api/liveApi";
import {postSavedDiscussion} from "../api/worldTurnApi";

vi.mock("../api/liveApi",async original => ({
  ...await original<typeof import("../api/liveApi")>(),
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
  const turn = crypto.randomUUID();
  const answer = "Answer " + sequence;
  return {turn_id:key,client_thread_id:key,owner_scope:{owner_id:world},surface,
    conversation:{conversation_id:id}, answer:{text:answer},
    saved_turn:{schema:"dmb_saved_turn_v1",turn_id:turn,trace_ref:{turn_id:turn},client_thread_id:key,
      client_turn_id:key,world_id:world,conversation_id:id,sequence,revision:2,status:"completed",
      user_text:message,assistant_text:answer,idempotency_key:crypto.randomUUID(),attachments:[],
      provenance:{world_id:world,surface_id:surface.surface_id,surface_instance_id:surface.instance_id,
        surface_resolution:"resolved",primary_work:{resolution:"absent"}}}};
}

type Registration = Parameters<typeof useDiscussionOrigin>[0];
function Mounted({surface}:{surface:Registration}) {
  const registration = useDiscussionOrigin(surface,"local",world);
  return <WorldAgentConversation worldId={world} surface={registration}/>;
}

function host(value:Registration) {
  return <StrictMode><WorldAgentConversationProvider worldId={world}>
    <Mounted surface={value}/>
  </WorldAgentConversationProvider></StrictMode>;
}

function send(text:string,enter=false) {
  const input = screen.getByRole("textbox");
  fireEvent.change(input,{target:{value:text}});
  if (enter) fireEvent.keyDown(input,{key:"Enter"});
  else fireEvent.click(screen.getByRole("button",{name:"Send message"}));
  expect(input).toHaveValue("");
  expect(screen.getByText(text)).toBeVisible();
}

beforeEach(() => {
  history.mockImplementation(async () => payload(page));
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
