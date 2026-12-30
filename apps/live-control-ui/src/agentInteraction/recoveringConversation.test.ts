import {afterEach, beforeEach, expect, it, vi} from "vitest";
import {getWorldTurnOutcome} from "../api/liveApi";
import {createRecoveringConversation} from "./recoveringConversation";
import type {Submit} from "./conversationController";

vi.mock("../api/liveApi", async (original) => ({
  ...await original<typeof import("../api/liveApi")>(),
  getWorldTurnOutcome: vi.fn(),
}));

const world = "world-one";
const conversation = "739adc89-f36f-4ca0-bd8b-770c1d86ae39";
const turn = "7739a830-db23-4c8d-a036-6ccd44bf6ba1";
const idempotency = "49d112f8-b5bf-45e6-bbd8-052b9b995ea6";
const origin = {surface:"plan", instance:"plan-one"} as const;
const text = "What did they choose?";

function found(key: string, status: "running" | "completed") {
  return {status:"found", saved_turn:{
    schema:"dmb_saved_turn_v1", world_id:world, conversation_id:conversation,
    client_turn_id:key, client_thread_id:key, turn_id:turn, idempotency_key:idempotency,
    sequence:1, revision:status === "completed" ? 3 : 2, status,
    user_text:text, assistant_text:status === "completed" ? "No choice was recorded." : null,
    trace_ref:{turn_id:turn}, attachments:[],
    provenance:{world_id:world,surface_id:origin.surface,surface_instance_id:origin.instance,
      surface_resolution:"resolved",primary_work:{resolution:"absent"}},
  }};
}

function disconnected() {
  const submit = vi.fn<Submit>().mockRejectedValue(new Error("Stream disconnected"));
  const session = createRecoveringConversation("user:gm",world,() => true,60_000,submit);
  expect(session.bind({expected_active_conversation_id:conversation,expected_pointer_revision:2})).toBe(true);
  const key = session.accept(text,origin)!;
  return {key,session,submit};
}

beforeEach(() => {
  vi.useFakeTimers({toFake:["Date","performance","setTimeout","clearTimeout"]});
  vi.mocked(getWorldTurnOutcome).mockReset();
});

afterEach(() => {
  localStorage.clear();
  vi.useRealTimers();
});

it.each([[1455,1750],[4160,4250]])("recovers the exact pending Send once its reply saves at %i ms",async (commitsAt,observedAt) => {
  const started = Date.now();
  vi.mocked(getWorldTurnOutcome).mockImplementation(async (_world,key) =>
    found(key, Date.now()-started >= commitsAt ? "completed" : "running"));
  const {key,session,submit} = disconnected();
  try {
    await vi.advanceTimersByTimeAsync(observedAt-1);
    expect(session.snapshot()[0]?.saved?.status).toBe("running");
    await vi.advanceTimersByTimeAsync(1);
    expect(session.snapshot()[0]?.saved).toMatchObject({
      key,turn,conversation,status:"completed",answer:"No choice was recorded.",
    });
    expect(submit).toHaveBeenCalledOnce();
    expect(vi.mocked(getWorldTurnOutcome).mock.calls.every(([scope,lookup,destination]) =>
      scope === world && lookup === key && destination === conversation)).toBe(true);
    const reads = vi.mocked(getWorldTurnOutcome).mock.calls.length;
    await vi.advanceTimersByTimeAsync(120_000);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(reads);
  } finally {session.dispose();}
});

it("backs off if the exact outcome has not been seen",async () => {
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  const {session,submit} = disconnected();
  try {
    await vi.advanceTimersByTimeAsync(2249);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(1);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(2);
    expect(submit).toHaveBeenCalledOnce();
    expect(session.snapshot()[0]?.saved).toBeUndefined();
  } finally {session.dispose();}
});

it("keeps the regular backoff after the short pending window",async () => {
  vi.mocked(getWorldTurnOutcome).mockImplementation(async (_world,key) => found(key,"running"));
  const {session,submit} = disconnected();
  try {
    await vi.advanceTimersByTimeAsync(7249);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(11);
    await vi.advanceTimersByTimeAsync(1);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(12);
    await vi.advanceTimersByTimeAsync(3000);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(13);
    expect(submit).toHaveBeenCalledOnce();
  } finally {session.dispose();}
});
