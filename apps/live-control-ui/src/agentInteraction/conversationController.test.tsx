import {useDiscussionOrigin, usePublishWorldBuildConversation, WorldAgentConversationProvider,
  WorldPlanConversationRegistration} from "./WorldAgentConversation";
import {useWorkingTarget} from "./workingTarget";
import {ConversationComposer, ConversationDeliveryStatus} from "./ConversationComposer";
import {createRecoveringConversation} from "./recoveringConversation";
import {useConversationComposerDrafts, composerDraftStorageKey} from "./conversationComposerDrafts";
import {useSyncExternalStore} from "react";
import {act, cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, expect, it, vi} from "vitest";
import {createConversation, workspaceIntake, type Delivery, type Origin, type SavedReply, type Submit} from "./conversationController";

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
  vi.unstubAllGlobals();
  sessionStorage.clear();
  localStorage.clear();
});

function saved(delivery: Delivery, sequence = 1): SavedReply {
  return {...delivery.message, world:delivery.world, conversation:"thread", turn:"turn-" + sequence,
    revision:3, sequence, answer:"Answer " + sequence, status:"completed"};
}

function RegisteredComposer({controller,surface}: {controller:ReturnType<typeof owner>;surface:Parameters<typeof useDiscussionOrigin>[0]}) {
  const {origin,draftReader,draftKey} = useDiscussionOrigin(surface,"local","world");
  return <Dock controller={controller} origin={origin} reader={draftReader} draftKey={draftKey}/>;
}

function BuildHost({target,localId}:{target:ReturnType<typeof useWorkingTarget>;localId:string}) {
  usePublishWorldBuildConversation(null,undefined,null,target,localId);
  return null;
}

function DocumentHost({copy}: {copy:Parameters<typeof useWorkingTarget>[0]}) {
  const target = useWorkingTarget(copy);
  if (copy.surface === "build") return <BuildHost target={target} localId={copy.localId}/>;
  return <WorldPlanConversationRegistration worldId="world" worldName="World"
    documentId={null} revision={null} surfaceInstanceId={copy.localId} readWorkingTarget={target}
    editBridge={null} draftGeneration={copy.generation} selectionGeneration={0}
    savedDirty={false} pageReady saveInFlight={false}/>;
}

function deferred() {
  const calls: Array<{delivery:Delivery; signal:AbortSignal; preview:(text:string)=>void; resolve:(row:SavedReply)=>void}> = [];
  const controller = owner((delivery, signal, preview) => new Promise(resolve => {
    calls.push({delivery, signal, preview, resolve});
  }));
  return {calls, controller};
}

function Dock({controller, origin, scope="test-thread", reader, draftKey}: {
  controller:ReturnType<typeof owner>; origin:Origin; scope?:string; reader?:Delivery["draftReader"];draftKey?:string;
}) {
  const rows = useSyncExternalStore(controller.subscribe, controller.snapshot);
  const {composerDrafts,setComposerDrafts,composerDraftWarning} = useConversationComposerDrafts(scope);
  const draft = draftKey ?? origin.surface + ":" + origin.instance;
  const text = composerDrafts[draft] ?? "";
  const setText = (value:string) => setComposerDrafts(before => ({...before,[draft]:value}));
  return <>
    <ul>{rows.map(row => <li key={row.key}>{row.text}<span>{row.saved?.answer ?? row.preview}</span>
      <ConversationDeliveryStatus row={row} owner={controller}/></li>)}</ul>
    {composerDraftWarning && <p>{composerDraftWarning}</p>}
    <ConversationComposer owner={controller} origin={origin} text={text} setText={setText} draftReader={reader}/>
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

vi.mock("../api/liveApi",async original=>({
  ...await original<typeof import("../api/liveApi")>(),
  getNativeGraphObjects:()=>new Promise(()=>{}),
}));
let finishPicker:()=>void;
vi.mock("../surface/SurfaceGraphReferenceInput",async original=>{
  await new Promise<void>(resolve=>{finishPicker=resolve;});
  return original();
});

it("keeps typing in the message if the picker loads after focus moved",async()=>{
  const {controller}=deferred();
  const picker={world:"world",draftKey:"build:page",open:false,setOpen:vi.fn(),change:vi.fn()};
  const composer=(open:boolean)=><ConversationComposer owner={controller} origin={build} text="Writing"
    setText={vi.fn()} picker={{...picker,open}}/>;
  const view=render(composer(false));
  const trigger=screen.getByRole("button",{name:"@ Reference"});
  trigger.focus();
  fireEvent.click(trigger);
  view.rerender(composer(true));
  const input=screen.getByRole("textbox");
  input.focus();
  await vi.waitFor(()=>expect(finishPicker).toBeTypeOf("function"));
  await act(async()=>finishPicker());
  await screen.findByRole("searchbox",{name:"Find an object"});
  expect(input).toHaveFocus();
  expect(input).toHaveValue("Writing");
});

it.each(["Send","Enter"])("freezes selected references at %s before the thread resolves", async activation => {
  const {controller,calls} = deferred();
  const selected = [{schema:"dmb_authored_graph_reference_v1" as const,managed_world_id:"world",native_world_id:"native",
    binding_version:2,graph_revision:"r2",node_id:"gate",label:"Gate 🗝️"}];
  const original = {...selected[0]!};
  const clear=vi.fn();
  render(<ConversationComposer owner={controller} origin={build} text="What happened?" setText={vi.fn()}
    references={selected} onAccepted={clear}/>);
  if (activation==="Enter") fireEvent.keyDown(screen.getByRole("textbox"),{key:"Enter"});
  else fireEvent.click(screen.getByRole("button",{name:"Send message"}));
  expect(clear).toHaveBeenCalledOnce();
  selected[0]!.label="Edited";
  selected.length=0;
  const row=controller.snapshot()[0]!;
  expect(row.references).toEqual([original]);
  expect(Object.isFrozen(row.references)).toBe(true);
  expect(Object.isFrozen(row.references![0])).toBe(true);
  controller.accept("What happened?",play);
  await act(async () => { controller.bind(empty); });
  expect(calls).toHaveLength(1);
  expect(calls[0]!.delivery.message).toMatchObject({references:[original],origin:build});
  await act(async () => calls[0]!.resolve(saved(calls[0]!.delivery)));
  expect(calls[1]!.delivery.message).not.toHaveProperty("references");
  expect(calls[1]!.delivery.message.origin).toEqual(play);
});

it.each([{managed_world_id:"other"},{label:"Gate\u0000"},{node_id:"gate\ud800"}])(
  "isolates unusable selections without dropping the message (%#)",async overrides=>{
  const {controller,calls}=deferred();
  controller.accept("What happened?",prep,null,{references:[{schema:"dmb_authored_graph_reference_v1",
    managed_world_id:"world",native_world_id:"native",binding_version:2,graph_revision:"r2",node_id:"gate",label:"Gate",...overrides}]});
  await act(async()=>{controller.bind(empty);});
  expect(calls[0]!.delivery.message.text).toBe("What happened?");
  expect(calls[0]!.delivery.message).not.toHaveProperty("references");
});

it.each([build, prep, play])("retains only the original reader across queued navigation from $surface", async origin => {
  const {controller,calls} = deferred();
  const reader = {current:vi.fn(),read:vi.fn()};
  const view = render(<Dock controller={controller} origin={origin} reader={reader}/>);
  const input = screen.getByRole("textbox");
  fireEvent.change(input,{target:{value:"Discuss this draft"}});
  fireEvent.keyDown(input,{key:"Enter"});
  expect(screen.getByText("Discuss this draft")).toBeVisible();
  expect(controller.snapshot()[0]).not.toHaveProperty("draftReader");
  view.rerender(<Dock controller={controller} origin={play} reader={{current:vi.fn(),read:vi.fn()}}/>);
  await act(async () => { controller.bind(empty); });
  expect(calls[0]!.delivery.draftReader).toBe(reader);
  expect(reader.current).not.toHaveBeenCalled();
  expect(reader.read).not.toHaveBeenCalled();
  await act(async () => calls[0]!.resolve(saved(calls[0]!.delivery)));
});

it("binds private Prep card reads independently of autosave and retires them on navigation", async () => {
  const {calls,controller} = deferred();
  const excerpt = {title:"Bridge", text:"A private toll.", selection:"", truncated:false};
  const read = vi.fn(() => excerpt);
  const card = {account:"local", worldId:"world", documentId:"doc", current:vi.fn(()=>true), read,
    watchExcerpt:vi.fn(()=>()=>{})};
  const host = (cardDraft:typeof card, saving=false, dirty=true) => <WorldAgentConversationProvider worldId="world">
    <WorldPlanConversationRegistration worldId="world" worldName="World" documentId="doc" revision={1}
      surfaceInstanceId="plan" cardDraft={cardDraft} editBridge={null} draftGeneration={1}
      selectionGeneration={0} savedDirty={dirty} pageReady saveInFlight={saving}/>
    <RegisteredComposer controller={controller} surface="plan"/>
  </WorldAgentConversationProvider>;
  const mounted = render(host(card));
  controller.bind(empty);
  const ask = async () => {
    const input = screen.getByRole("textbox");
    fireEvent.change(input,{target:{value:"What could happen next?"}});
    await act(async () => fireEvent.keyDown(input,{key:"Enter"}));
    return calls.at(-1)!;
  };
  const first = await ask();
  mounted.rerender(host(card,true));
  expect(read).not.toHaveBeenCalled();
  expect(JSON.stringify(first.delivery.message)).not.toContain(excerpt.text);
  expect(first.delivery.draftReader?.read()).toEqual(excerpt);
  mounted.rerender(host(card,false,false));
  expect(first.delivery.draftReader?.current(first.delivery.message.origin)).toBe(true);
  card.current.mockReturnValueOnce(false);
  expect(first.delivery.draftReader?.read()).toBeNull();
  mounted.rerender(host({...card}));
  mounted.rerender(host(card));
  expect(first.delivery.draftReader?.read()).toBeNull();
  await act(async () => first.resolve(saved(first.delivery)));
  for (const changed of [{account:"other"}, {worldId:"other"}, {documentId:"other"}]) {
    mounted.rerender(host({...card,...changed}));
    const call = await ask();
    expect(call.delivery.draftReader?.read() ?? null).toBeNull();
    await act(async () => call.resolve(saved(call.delivery,calls.length)));
  }
  expect(read).toHaveBeenCalledTimes(1);
});

it.each(["build","plan"] as const)("only reads the registered %s selection on demand", async surface => {
  const {calls,controller} = deferred();
  const textBetween = vi.fn((from:number,to:number) => "Lantern".slice(from,to));
  const listeners = new Map<string,()=>void>();
  const editor = {isEditable:true, state:{doc:{content:{size:7},textBetween},selection:{from:2,to:4}},
    on:(name:string,fn:()=>void)=>listeners.set(name,fn),off:(name:string)=>listeners.delete(name)};
  const copy = {surface,worldId:"world",localId:"private-local-id",generation:1,editable:true,
    editor:editor as unknown as import("@tiptap/core").Editor, title:"Ferry",populated:true,
    documentId:null,revision:null,dirty:true};
  const host = (editable:boolean) => <WorldAgentConversationProvider worldId="world">
    <DocumentHost copy={{...copy,editable}}/><RegisteredComposer controller={controller} surface={surface}/>
  </WorldAgentConversationProvider>;
  const mounted = render(host(true));
  controller.bind(empty);
  const ask = async () => {
    const input = screen.getByRole("textbox");
    fireEvent.change(input,{target:{value:"What could happen next?"}});
    await act(async () => fireEvent.keyDown(input,{key:"Enter"}));
  };
  await ask();
  const first = calls[0]!.delivery;
  expect(textBetween).not.toHaveBeenCalled();
  expect(JSON.stringify(first.message)).not.toContain(copy.localId);
  expect(first.draftReader?.read()).toEqual({title:"Ferry",text:"Lantern",selection:"nt",truncated:false});
  act(() => listeners.get("selectionUpdate")!());
  expect(first.draftReader?.read()).toBeNull();
  await act(async () => calls[0]!.resolve(saved(first)));
  await ask();
  const second = calls[1]!.delivery;
  expect(second.draftReader?.current(second.message.origin)).toBe(true);
  mounted.rerender(host(false));
  expect(second.draftReader?.read()).toBeNull();
  await act(async () => calls[1]!.resolve(saved(second,2)));
  await ask();
  const third = calls[2]!.delivery;
  expect(third.draftReader?.read() ?? null).toBeNull();
  expect(textBetween).toHaveBeenCalledTimes(2);
  await act(async () => calls[2]!.resolve(saved(third,3)));
  expect(screen.getByText("Answer 3")).toBeVisible();
});

it.each(["build","plan","play"] as const)("restores unsent %s prose after navigation and remount", surface => {
  const {controller} = deferred();
  const host = (active:Parameters<typeof useDiscussionOrigin>[0]) => <WorldAgentConversationProvider worldId="world">
    <RegisteredComposer controller={controller} surface={active}/>
  </WorldAgentConversationProvider>;
  const mounted = render(host(surface));
  const input = () => screen.getByRole("textbox");
  fireEvent.change(input(), {target:{value:"Unfinished idea"}});
  mounted.rerender(host(surface === "play" ? "build" : "play"));
  expect(input()).toHaveValue("");
  mounted.rerender(host(surface));
  expect(input()).toHaveValue("Unfinished idea");
  mounted.unmount();
  render(host(surface));
  expect(input()).toHaveValue("Unfinished idea");
});

it("adopts an unscoped Send once before binding and keeps its original identity",async()=>{
  const {controller,calls}=deferred();
  const message=workspaceIntake("Keep going.","admission-home");
  expect(controller.adopt(message)).toBe(message.key);
  expect(controller.adopt({...message,text:"Changed"})).toBeNull();
  await Promise.resolve();
  expect(calls).toHaveLength(0);
  controller.bind(bound);
  expect(controller.adopt(workspaceIntake("Later","other"))).toBeNull();
  await Promise.resolve();
  expect(calls).toHaveLength(1);
  expect(calls[0]!.delivery.message).toMatchObject({...message,observedReply:null});
  calls[0]!.resolve(saved(calls[0]!.delivery));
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
  expect(screen.getByText("Checking for a saved reply…")).toBeVisible();
  await act(async () => { controller.accept("Second local", prep); });
  await act(async () => calls[1]!.resolve(saved(calls[1]!.delivery, 1)));
  await act(async () => { controller.reconcile(saved(first.delivery, 2)); });
  expect(screen.queryByText("Partial answer")).toBeNull();
  expect(screen.queryByText("Checking for a saved reply…")).toBeNull();
  const items = screen.getAllByRole("listitem");
  expect(items[0]).toHaveTextContent("Second localAnswer 1");
  expect(items[1]).toHaveTextContent("First localAnswer 2");
  expect(calls).toHaveLength(2);
});

function gesture(text:string, enter:boolean) {
  const input = screen.getByRole("textbox");
  fireEvent.change(input,{target:{value:text}});
  if (enter) fireEvent.keyDown(input,{key:"Enter"});
  else fireEvent.click(screen.getByRole("button",{name:"Send message"}));
  expect(input).toHaveValue("");
  expect(input).toHaveFocus();
  expect(screen.getAllByText(text)).toHaveLength(1);
}

for (const origin of [build,prep,play]) {
  it.each([true,false])(`${origin.surface} accepts while unbound, cancels only queued work and keeps focus (Enter %s)`,async enter => {
    vi.useFakeTimers();
    const {controller,calls} = deferred();
    render(<Dock controller={controller} origin={origin}/>);
    gesture("What could go wrong?",enter);
    await act(async () => {await vi.advanceTimersByTimeAsync(1001);});
    expect(screen.getByRole("status")).toHaveTextContent("Kept in this tab");
    fireEvent.click(screen.getByRole("button",{name:"Cancel send"}));
    gesture("Tell me about him.",!enter);
    await act(async () => {controller.bind(bound);});
    expect(calls.map(call => call.delivery.message.text)).toEqual(["Tell me about him."]);
    expect(screen.queryByRole("button",{name:"Cancel send"})).toBeNull();
    expect(screen.getByText("Cancelled before sending.")).toBeVisible();
    await act(async () => calls[0]!.resolve(saved(calls[0]!.delivery)));
    expect(screen.getByRole("textbox")).toHaveFocus();
  });

  it.each([true,false])(`${origin.surface} keeps sending through storage denial and a stalled reply (Enter %s)`,async enter => {
    vi.useFakeTimers();
    vi.stubGlobal("localStorage",undefined);
    vi.stubGlobal("sessionStorage",undefined);
    const submit = vi.fn<Submit>()
      .mockImplementationOnce(() => new Promise<never>(() => {}))
      .mockImplementationOnce(async delivery => saved(delivery,2));
    const controller = createRecoveringConversation("account","world",() => true,1000,submit);
    owners.add(controller);
    controller.bind(bound);
    render(<Dock controller={controller} origin={origin}/>);
    gesture("What makes this fight interesting?",enter);
    await act(async () => {await vi.advanceTimersByTimeAsync(1001);});
    expect(screen.getByRole("status")).toHaveTextContent("may lose track");
    expect(screen.getByRole("button",{name:"Check reply"})).toBeEnabled();
    gesture("Give me a quieter option.",!enter);
    await act(async () => {});
    expect(screen.getByText("Answer 2")).toBeVisible();
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(submit).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("textbox")).toHaveFocus();
  });
}

it("leaves composing, modified and repeated Enter alone and preserves the exact submitted text",async () => {
  const {controller,calls} = deferred();
  controller.bind(bound);
  render(<Dock controller={controller} origin={prep}/>);
  const input = screen.getByRole("textbox");
  const text = "  A second line\nabout the gate.  ";
  fireEvent.change(input,{target:{value:text}});
  for (const modifier of [{isComposing:true},{keyCode:229},{shiftKey:true},{ctrlKey:true},{altKey:true},{metaKey:true},{repeat:true}])
    fireEvent.keyDown(input,{key:"Enter",...modifier});
  expect(input).toHaveValue(text);
  expect(controller.snapshot()).toHaveLength(0);
  fireEvent.keyDown(input,{key:"Enter"});
  fireEvent.submit(screen.getByRole("form"));
  await act(async () => {});
  expect(calls).toHaveLength(1);
  expect(calls[0]!.delivery.message.text).toBe(text);
});

it.each([build,prep,play])("$surface isolates new conversations during a stalled first send and preserves the old draft",async origin => {
  const previous = deferred();
  previous.controller.bind(empty);
  const view = render(<Dock controller={previous.controller} origin={origin}/>);
  gesture("First send",true);
  await act(async () => {});
  fireEvent.change(screen.getByRole("textbox"),{target:{value:"An unsent thought"}});
  const next = deferred();
  next.controller.bind(empty);
  view.rerender(<Dock controller={next.controller} origin={origin} scope="new-thread"/>);
  expect(screen.getByRole("textbox")).toHaveValue("");
  expect(screen.queryByText("First send")).toBeNull();
  gesture("Start somewhere else",false);
  await act(async () => {});
  expect(next.calls[0]?.delivery.message.text).toBe("Start somewhere else");
  await act(async () => previous.calls[0]!.resolve(saved(previous.calls[0]!.delivery)));
  expect(screen.queryByText("Answer 1")).toBeNull();
  expect(screen.getByRole("textbox")).toHaveFocus();
  view.rerender(<Dock controller={previous.controller} origin={origin}/>);
  expect(screen.getByRole("textbox")).toHaveValue("An unsent thought");
  expect(screen.getByText("Answer 1")).toBeVisible();
});

it.each([build,prep,play])("$surface preserves malformed drafts and pending data while repeated questions settle",async origin => {
  const slot = 'buddy.discussion.v1:["account","world"]:45511017-e527-49ba-9e1a-906d5dcf691b';
  const draft = composerDraftStorageKey("test-thread");
  localStorage.setItem(slot,"{");
  sessionStorage.setItem(draft,"{");
  let sequence = 0;
  const submit = vi.fn<Submit>(async delivery => saved(delivery,++sequence));
  const controller = createRecoveringConversation("account","world",() => true,1000,submit);
  owners.add(controller);
  controller.bind(bound);
  render(<Dock controller={controller} origin={origin}/>);
  gesture("Tell me about him.",false);
  await act(async () => {});
  fireEvent.change(screen.getByRole("textbox"),{target:{value:"Tell me about him."}});
  fireEvent.keyDown(screen.getByRole("textbox"),{key:"Enter"});
  await act(async () => {});
  expect(screen.getAllByText("Tell me about him.")).toHaveLength(2);
  expect(screen.getByText("Answer 2")).toBeVisible();
  expect(submit).toHaveBeenCalledTimes(2);
  expect(localStorage.getItem(slot)).toBe("{");
  expect(sessionStorage.getItem(draft)).toBe("{");
});

it.each(["accepted","running"] as const)("preserves confirmed receipt after a %s turn loses contact",async status => {
  vi.useFakeTimers();
  const {controller,calls} = deferred();
  controller.bind(bound);
  render(<Dock controller={controller} origin={prep}/>);
  gesture("Where did she go?",true);
  await act(async () => {});
  const first = calls[0]!;
  await act(async () => first.resolve({...saved(first.delivery),status,answer:null}));
  await act(async () => {await vi.advanceTimersByTimeAsync(1001);});
  for (const recovery of ["timeout","paused","inaccessible","unseen"] as const) {
    act(() => controller.note(first.delivery.message.key,{recovery}));
    expect(screen.getByRole("status")).toHaveTextContent("Message received.");
    expect(screen.getByRole("status")).not.toHaveTextContent("unconfirmed");
  }
  expect(screen.getAllByRole("listitem")).toHaveLength(1);
});

it("keeps independent clocks while two messages wait on the same conversation", async () => {
  let now=0, seq=0;
  const clock=vi.spyOn(performance,"now").mockImplementation(()=>now);
  try {
    const c=owner(async(delivery,_signal,preview)=>{
      preview(" ");
      now+=10;
      preview("One");
      now+=5;
      preview("One more");
      return saved(delivery,++seq);
    });
    const a=c.accept("First",prep)!;
    now=5;
    const b=c.accept("Second",prep)!;
    c.bind(bound);
    for(let i=0;i<8;i++) await Promise.resolve();
    expect(c.timing(a)?.elapsed).toEqual({submit:5,preview:15,completed:20});
    expect(c.timing(b)?.elapsed).toEqual({submit:15,preview:25,completed:30});
    c.dispose();
    expect(c.timing(a)).toBeUndefined();
  } finally { clock.mockRestore(); }
});

it("starts a separate retry clock and rejects a completion from another World",async ()=>{
  let seq=0;
  const c=owner(async delivery=>saved(delivery,++seq));
  c.bind(bound);
  const first=c.accept("Question",prep)!;
  await vi.waitFor(()=>expect(c.timing(first)?.elapsed.completed).toBeDefined());
  const retry=c.accept("Question",prep,null,{retry:{turn_id:"turn-1",revision:3}})!;
  expect(c.timing(retry)).not.toBe(c.timing(first));
  await Promise.resolve();
  expect(c.reconcile({...c.snapshot()[0]!.saved!,key:retry,world:"other",sequence:2,turn:"turn-2"})).toBe(false);
  expect(c.timing(retry)?.elapsed.completed).toBeUndefined();
  await vi.waitFor(()=>expect(c.timing(retry)?.elapsed.completed).toBeDefined());
});
