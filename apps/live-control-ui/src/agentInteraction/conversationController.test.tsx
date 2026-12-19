import {useState, useSyncExternalStore} from "react";
import {act, cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, expect, it, vi} from "vitest";
import {createConversation, type Delivery, type Origin, type SavedReply, type Submit} from "./conversationController";

const prep: Origin = {surface:"plan", instance:"prep-1"};
const play: Origin = {surface:"play", instance:"run-2"};
const build: Origin = {surface:"build", instance:"page-1"};
const empty = {expected_active_conversation_id:null, expected_pointer_revision:0};
const bound = {expected_active_conversation_id:"thread", expected_pointer_revision:1};
const owners = new Set<ReturnType<typeof createConversation>>();

function owner(submit: Submit) {
  const controller = createConversation("account", "world", submit, 1000);
  owners.add(controller);
  return controller;
}

afterEach(() => {
  cleanup();
  owners.forEach(c => c.dispose());
  owners.clear();
  vi.useRealTimers();
});

function saved(delivery: Delivery, sequence = 1): SavedReply {
  return {...delivery.message, world:delivery.world, conversation:"thread", turn:"turn-" + sequence,
    revision:3, sequence, answer:"Answer " + sequence, status:"completed"};
}

function deferred() {
  const calls: Array<{delivery:Delivery; signal:AbortSignal; preview:(text:string)=>void; resolve:(row:SavedReply)=>void}> = [];
  const controller = owner((delivery, signal, preview) => new Promise(resolve => {
    calls.push({delivery, signal, preview, resolve});
  }));
  return {calls, controller};
}

// Deliberately no editor or readiness adapter in this mounted consumer.
function Dock({controller, origin}: {controller:ReturnType<typeof owner>; origin:Origin}) {
  const rows = useSyncExternalStore(controller.subscribe, controller.snapshot);
  const [text, setText] = useState("");
  const send = () => { if (controller.accept(text, origin)) setText(""); };
  return <>
    <ul>{rows.map(row => <li key={row.key}>{row.text}<span>{row.saved?.answer ?? row.preview}</span>
      <output>{row.observation}</output></li>)}</ul>
    <textarea aria-label="Message" value={text} onChange={event => setText(event.target.value)}
      onKeyDown={event => {
        if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
          event.preventDefault();
          send();
        }
      }}/>
    <button onClick={send}>Send</button>
  </>;
}

it.each([build, prep, play])("accepts before binding on $surface and preserves each origin through navigation", async origin => {
  const {controller, calls} = deferred();
  const view = render(<Dock controller={controller} origin={origin}/>);
  const input = screen.getByRole("textbox");
  fireEvent.change(input, {target:{value:"Two ideas"}});
  fireEvent.click(screen.getByRole("button"));
  expect(screen.getByText("Two ideas")).toBeVisible();
  expect(input).toHaveValue("");
  view.rerender(<Dock controller={controller} origin={play}/>);
  fireEvent.change(input, {target:{value:"Correction. No collapsing floors."}});
  fireEvent.keyDown(input, {key:"Enter"});
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
  expect(calls).toHaveLength(0);
  await act(async () => { controller.bind(empty); });
  expect(calls).toHaveLength(1);
  const first = calls[0]!;
  expect(first.delivery.message.origin).toEqual(origin);
  expect(first.delivery.baseline).toEqual({...empty, observed_reply_id:null});
  act(() => first.preview("Thinking about the alley"));
  expect(screen.getByText("Thinking about the alley")).toBeVisible();
  await act(async () => first.resolve(saved(first.delivery)));
  expect(screen.getByText("Answer 1")).toBeVisible();
  expect(calls).toHaveLength(2);
  expect(calls[1]!.delivery.message.origin).toEqual(play);
  expect(calls[1]!.delivery.baseline).toEqual({...bound, observed_reply_id:null});
  expect(controller.bind({...bound,expected_active_conversation_id:"other"})).toBe(false);
});

it("keeps repeated messages distinct and cancels only undispatched work", async () => {
  const {controller, calls} = deferred();
  controller.bind(bound);
  expect(controller.accept("  ", prep)).toBeNull();
  const a = controller.accept("Go deeper", prep)!;
  const b = controller.accept("Go deeper", prep)!;
  await Promise.resolve();
  expect(a).not.toBe(b);
  expect(controller.cancel(a)).toBe(false);
  expect(controller.cancel(b)).toBe(true);
  calls[0]!.resolve(saved(calls[0]!.delivery));
  await Promise.resolve();
  await Promise.resolve();
  expect(calls).toHaveLength(1);
  expect(controller.snapshot().map(row => row.observation)).toEqual(["settled","cancelled"]);
});

it("does not create a second thread after losing a first response", async () => {
  vi.useFakeTimers();
  const {controller, calls} = deferred();
  controller.bind(empty);
  controller.accept("One", build);
  controller.accept("Two", prep);
  await vi.advanceTimersByTimeAsync(1001);
  expect(controller.snapshot().map(row => row.observation)).toEqual(["uncertain","held"]);
  expect(calls[0]!.signal.aborted).toBe(true);
  expect(calls).toHaveLength(1);
  const reply = saved(calls[0]!.delivery);
  expect(controller.reconcile({...reply, world:"other"})).toBe(false);
  expect(controller.reconcile(reply)).toBe(true);
  await Promise.resolve();
  expect(calls).toHaveLength(2);
  expect(calls[1]!.delivery.baseline.expected_active_conversation_id).toBe("thread");
});

it("reconciles history before terminal, with no duplicate or stale preview", async () => {
  const {controller, calls} = deferred();
  controller.bind(bound);
  controller.accept("Original", play);
  await Promise.resolve();
  const first = calls[0]!;
  const receipt = saved(first.delivery);
  for (const change of [{text:"other"},{key:"other"},{conversation:"other"},{origin:prep},{sequence:0}])
    expect(controller.reconcile({...receipt,...change})).toBe(false);
  expect(controller.reconcile({...receipt, answer:null, status:"running", revision:2})).toBe(true);
  expect(controller.reconcile({...receipt, revision:1})).toBe(false);
  expect(controller.reconcile({...receipt, turn:"wrong"})).toBe(false);
  expect(controller.reconcile(receipt)).toBe(true);
  first.preview("late");
  first.resolve({...receipt,answer:"stale"});
  await Promise.resolve();
  expect(controller.snapshot()).toHaveLength(1);
  expect(controller.snapshot()[0]).toMatchObject({observation:"settled",saved:receipt,preview:undefined});
});

it("isolates a timed-out request and ignores callbacks after identity loss", async () => {
  vi.useFakeTimers();
  const {controller, calls} = deferred();
  controller.bind(bound);
  controller.accept("One", prep);
  await vi.advanceTimersByTimeAsync(1001);
  controller.accept("Two", prep);
  await Promise.resolve();
  expect(calls).toHaveLength(2);
  controller.dispose();
  expect(calls[1]!.signal.aborted).toBe(true);
  for (const item of calls) item.resolve(saved(item.delivery));
  await Promise.resolve();
  expect(controller.snapshot()).toEqual([]);
  expect(controller.accept("Another", prep)).toBeNull();
});

it("holds input while the original scope resolves and never delivers cancelled rows", async () => {
  vi.useFakeTimers();
  const {controller, calls} = deferred();
  const key = controller.accept("Do not send this", build)!;
  controller.accept("Keep this one", play);
  await vi.advanceTimersByTimeAsync(1001);
  expect(controller.snapshot().map(row => row.observation)).toEqual(["held", "held"]);
  expect(controller.cancel(key)).toBe(true);
  expect(controller.bind(bound)).toBe(true);
  await Promise.resolve();
  expect(calls.map(call => call.delivery.message.text)).toEqual(["Keep this one"]);
});

it("never retries an unverifiable terminal and keeps later intake available", async () => {
  const {controller, calls} = deferred();
  controller.bind(bound);
  controller.accept("One", prep);
  await Promise.resolve();
  const first = calls[0]!;
  first.resolve({...saved(first.delivery), key:"foreign"});
  await Promise.resolve();
  expect(controller.snapshot()[0]!.observation).toBe("uncertain");
  controller.accept("Two", play);
  await Promise.resolve();
  expect(calls.map(call => call.delivery.message.text)).toEqual(["One","Two"]);
  expect(controller.reconcile(saved(first.delivery))).toBe(true);
  expect(calls[1]!.signal.aborted).toBe(false);
  expect(controller.reconcile(saved(calls[1]!.delivery))).toBe(false);
  expect(controller.reconcile(saved(calls[1]!.delivery, 2))).toBe(true);
});

it("accepts text without secure-context randomUUID or persistent storage", () => {
  const {controller} = deferred();
  const getRandomValues = crypto.getRandomValues.bind(crypto);
  vi.stubGlobal("crypto", {getRandomValues});
  vi.stubGlobal("localStorage", null);
  vi.stubGlobal("sessionStorage", null);
  try {
    expect(controller.accept("A question", build)).toMatch(/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/);
    expect(controller.snapshot()[0]!.text).toBe("A question");
  } finally {
    vi.unstubAllGlobals();
  }
});
it("keeps uncertainty visible beside partial prose and reorders late admissions", async () => {
  vi.useFakeTimers();
  const {controller, calls} = deferred();
  controller.bind(bound);
  render(<Dock controller={controller} origin={build}/>);
  await act(async () => { controller.accept("First local", build); });
  const first = calls[0]!;
  act(() => first.preview("Partial answer"));
  await act(async () => { await vi.advanceTimersByTimeAsync(1001); });
  expect(screen.getByText("Partial answer")).toBeVisible();
  expect(screen.getByText("uncertain")).toBeVisible();
  await act(async () => { controller.accept("Second local", prep); });
  await act(async () => calls[1]!.resolve(saved(calls[1]!.delivery, 1)));
  await act(async () => { controller.reconcile(saved(first.delivery, 2)); });
  expect(screen.queryByText("Partial answer")).toBeNull();
  expect(screen.queryByText("uncertain")).toBeNull();
  const items = screen.getAllByRole("listitem");
  expect(items[0]).toHaveTextContent("Second localAnswer 1");
  expect(items[1]).toHaveTextContent("First localAnswer 2");
  expect(calls).toHaveLength(2);
});
