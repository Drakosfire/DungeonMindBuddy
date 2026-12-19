import {StrictMode} from "react";
import {act, cleanup, fireEvent, render, screen, waitFor} from "@testing-library/react";
import {afterEach, beforeEach, expect, it, vi} from "vitest";
import {WorldAgentConversation, WorldAgentConversationProvider, useDiscussionOrigin} from "./WorldAgentConversation";
import type {WorkspaceBinding} from "./WorldConversationSession";
import type {DiscussionRequest} from "../api/buildConstructionStream";
import {apiFetch,getWorldTurnOutcome,getWorldAgentConversationHistory} from "../api/liveApi";
import {postSavedDiscussion} from "../api/worldTurnApi";

vi.mock("../api/liveApi",async original => ({
  ...await original<typeof import("../api/liveApi")>(),
  apiFetch:vi.fn(), getWorldAgentConversationHistory:vi.fn(), getWorldTurnOutcome:vi.fn(),
}));
vi.mock("../api/worldTurnApi",() => ({postSavedDiscussion:vi.fn()}));

const id = "718d230c-1c12-4795-b4ab-8ef21ef13612";
const page = {schema:"dmb_agent_conversation_history_v1",world_id:"world",
  conversation_state:"active",active_conversation_id:id,conversation_id:id,
  pointer_revision:3,turns:[],next_before_sequence:null} as const;
const history = vi.mocked(getWorldAgentConversationHistory);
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

function Mounted({surface}:{surface:WorkspaceBinding["origin"]["surface"]}) {
  const registration = useDiscussionOrigin(surface,"local",world);
  return <WorldAgentConversation worldId={world} surface={registration}/>;
}

function host(value:WorkspaceBinding | WorkspaceBinding["origin"]["surface"]) {
  return <StrictMode><WorldAgentConversationProvider worldId={world}>
    {typeof value === "string" ? <Mounted surface={value}/> :
      <WorldAgentConversation worldId={world} surface={value}/>}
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
  history.mockResolvedValue({...page,turns:[]});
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
  history.mockImplementation(async () => {await blocked;return {...page,turns:[]};});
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
  history.mockResolvedValue({...page,world_id:"foreign",turns:[]});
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

it("resumes a lost acknowledgment by exact lookup after remount without replay", async () => {
  post.mockImplementationOnce(() => new Promise(()=>{}));
  const view = render(host("plan"));
  send("Recover this.");
  await waitFor(() => expect(post).toHaveBeenCalledOnce());
  const reply = response(post.mock.calls[0][0],1);
  view.unmount();
  expect(post.mock.calls[0][1].aborted).toBe(true);
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"found",saved_turn:reply.saved_turn});
  history.mockResolvedValue({...page,turns:[{
    turn_id:reply.saved_turn.turn_id,sequence:1,user_text:"Recover this.",assistant_text:null,
    lifecycle_status:"running",provenance:reply.saved_turn.provenance,
  }]} as unknown as Awaited<ReturnType<typeof getWorldAgentConversationHistory>>);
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
