import {afterEach, beforeEach, expect, it, vi} from "vitest";
import {createRecoveringConversation} from "./recoveringConversation";
import {apiFetch, authenticatedApiFetch, getWorldTurnOutcome} from "../api/liveApi";
import {guestBuildActive} from "../guestWorld/guestBuildSession";
import {decodeDiscussion, discussionTransport, readDiscussion} from "./conversationDelivery";
import {createConversation, type Delivery} from "./conversationController";

vi.mock("../api/liveApi", () => ({apiFetch:vi.fn(), authenticatedApiFetch:vi.fn(), getWorldTurnOutcome:vi.fn()}));
vi.mock("../guestWorld/guestBuildSession", () => ({guestBuildActive:vi.fn()}));

const key = "45511017-e527-49ba-9e1a-906d5dcf691b";
const conversation = "718d230c-1c12-4795-b4ab-8ef21ef13612";
const turn = "031cca8d-a0b7-4b2f-a8bf-92aeee21361c";
const message = {text:"What makes this fight interesting?", key, observedReply:null,
  origin:{surface:"plan" as const, instance:"prep"}};
const baseline = {expected_active_conversation_id:conversation, expected_pointer_revision:4, observed_reply_id:null};
const delivery: Delivery = {message, world:"w", account:"a", baseline};
function fixture({message:m,world}: Delivery = delivery) {
  const provenance = {world_id:world, surface_id:m.origin.surface, surface_instance_id:m.origin.instance,
    surface_resolution:"resolved", primary_work:{resolution:"absent"}};
  const saved_turn = {schema:"dmb_saved_turn_v1", turn_id:turn, client_thread_id:m.key, client_turn_id:m.key,
    world_id:world, conversation_id:conversation, sequence:1, revision:3, status:"completed",
    user_text:m.text, assistant_text:"Make the flood a choice.", provenance,
    idempotency_key:"54e984f4-12a5-52c4-9479-c5cb24ac0278", trace_ref:{turn_id:turn}, attachments:[]};
  return {turn_id:m.key, client_thread_id:m.key, owner_scope:{owner_id:world},
    surface:{surface_id:m.origin.surface, instance_id:m.origin.instance},
    conversation:{conversation_id:conversation}, answer:{text:saved_turn.assistant_text}, saved_turn};
}

function compactFixture(d = delivery) {
  const {answer: _answer, ...terminal} = fixture(d);
  return {schema:"dmb_saved_discussion_terminal_v1", ...terminal};
}

it("keeps the reply when selected input is ambiguous, invalid or from another World",()=>{
  const saved=fixture().saved_turn;
  const reference={schema:"dmb_authored_graph_reference_v1",managed_world_id:"w",native_world_id:"native",
    binding_version:1,graph_revision:"revision",node_id:"gate",label:"Gate"};
  const value={schema:"dmb_authored_references_v2",references:[reference]};
  const attachment={kind:"authored_references",value};
  expect(decodeDiscussion(delivery,{...saved,attachments:[attachment]}).authored_references).toEqual(value);
  for(const attachments of [[attachment,attachment],[{...attachment,value:null}],
      [{...attachment,value:{...value,references:[{...reference,managed_world_id:"other"}]}}]]){
    const reply=decodeDiscussion(delivery,{...saved,attachments});
    expect(reply.authored_references).toBeUndefined();
    expect(reply.answer).toBe(saved.assistant_text);
  }
});

it("only offers editors for one matching chat draft receipt and preserves ordinary prose",()=>{
  const saved=fixture().saved_turn;
  const receipt={kind:"action",family:"chat_drafts",turn_id:turn,draft_count:2};
  expect(decodeDiscussion(delivery,{...saved,attachments:[receipt]}).conversation_draft_count).toBe(2);
  for(const attachments of [[receipt,receipt],[{...receipt,turn_id:key}],[{...receipt,family:"conversation_draft"}],
    [receipt,{kind:"action",family:"plan_authoring"}],...[0,-1,1.5,129,"2"].map(draft_count=>[{...receipt,draft_count}])]) {
    const reply=decodeDiscussion(delivery,{...saved,attachments});
    expect(reply.conversation_draft_count).toBeUndefined();
    expect(reply.answer).toBe(saved.assistant_text);
  }
});

const current = (account:string,world:string) => account === "a" && world === "w";
beforeEach(() => vi.resetAllMocks());

it.each(["build","plan","play","workspace"] as const)("streams %s and settles from the single POST", async surface => {
  const d = {...delivery,message:{...message,origin:{surface, instance:"work"}}};
  const preview = vi.fn();
  const expected = compactFixture(d);
  vi.mocked(apiFetch).mockImplementationOnce(async (path,init,decode,onDispatch) => {
    expect(path).toBe("/api/live/agent/turn");
    expect(init?.method).toBe("POST");
    expect(init?.headers).toMatchObject({Prefer:"return=saved-turn", Accept:"text/event-stream",
      "X-Buddy-Saved-Discussion":"compact-v1", "X-Buddy-Retrieval-Stream":"1", "X-Buddy-Reply-Stream":"1"});
    expect(JSON.parse(String(init?.body))).toEqual({
      schema:"dmb_agent_turn_request_v1",client_thread_id:key,turn_id:key,message:message.text,
      owner_scope:{kind:"world",world_id:"w"},surface:{surface_id:surface,instance_id:"work"},
      primary_work:null,client_work_state:"none",graph_selection:null,conversation_baseline:baseline,
      graph_request:{mode:"world",world_id:"w",campaign_id:null,revision_pin:null,
        focus:{kind:"none",session_id:null,campaign_id:null}},
    });
    onDispatch!();
    const frames = [{sequence:1,stage:"native_retrieval"},
      {sequence:2,stage:"hop",from_id:"a",to_id:"b",from_label:"North Gate",to_label:"Watchtower"}];
    const data = [{kind:"retrieval_trail",frames},{kind:"reply_context_ready"},{kind:"reply_text",sequence:1,text:"Make "},
      {kind:"reply_text",sequence:2,text:"the flood"},{kind:"result",response:expected}]
      .map(event => "data: "+JSON.stringify({schema:"dmb_build_turn_stream_v1",client_turn_id:key,...event})+"\n\n").join("");
    return decode!(new Response(data, {headers:{"Content-Type":"text/event-stream"}}), () => {});
  });
  const observe = vi.fn();
  const reply = await discussionTransport(current)(d,new AbortController().signal,preview,observe);
  expect(preview.mock.calls).toEqual([["Make "],["Make the flood"]]);
  expect(observe.mock.calls).toEqual([[{kind:"retrieval",frames:[
    {sequence:1,stage:"native_retrieval"},
    {sequence:2,stage:"hop",from_id:"a",to_id:"b",from_label:"North Gate",to_label:"Watchtower"},
  ]}],[{kind:"context_ready"}]]);
  expect(reply.answer).toBe(expected.saved_turn.assistant_text);
  expect(apiFetch).toHaveBeenCalledTimes(1);
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
});

it.each(["build","plan","play","workspace"] as const)("posts selections once from %s and recovers by key",async surface=>{
  const references:import("../api/types").AuthoredReference[]=[
    {schema:"dmb_authored_source_reference_v1",managed_world_id:"w",native_world_id:"native",binding_version:1,
      knowledge_revision:"r1",source_artifact_id:"a",source_revision_id:"v",evidence_ref_id:"b",content_sha256:"a".repeat(64),
      selection_kind:"section",section_id:"b".repeat(64),label:"Pier"},
    {schema:"dmb_authored_graph_reference_v1",managed_world_id:"w",native_world_id:"native",
      binding_version:1,graph_revision:"revision",node_id:"gate",label:"Gate"}];
  const d={...delivery,message:{...message,origin:{surface,instance:"original"},references}};
  const value={schema:"dmb_authored_references_v2",references};
  const saved_turn={...fixture(d).saved_turn,attachments:[{kind:"authored_references",value}]};
  vi.mocked(apiFetch).mockRejectedValue(new Error("lost"));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"found",saved_turn});
  const signal=new AbortController().signal;
  const reply=await discussionTransport(current)(d,signal,vi.fn());
  expect(apiFetch).toHaveBeenCalledOnce();
  const body=JSON.parse(String(vi.mocked(apiFetch).mock.calls[0]![1]!.body));
  expect(body).toMatchObject({surface:{surface_id:surface,instance_id:"original"},authored_references:value});
  expect(body).not.toHaveProperty("build_authored_references");
  expect(getWorldTurnOutcome).toHaveBeenCalledWith("w",key,conversation,{signal});
  expect(reply.authored_references).toEqual(value);
});

it.each([["legacy", fixture()], ["compact", compactFixture()]])(
  "settles %s JSON without a second read", async (_name, response) => {
    vi.mocked(apiFetch).mockResolvedValue(response);
    const reply = await discussionTransport(current,false)(delivery,new AbortController().signal,vi.fn());
    expect(reply.turn).toBe(turn);
    expect(reply.answer).toBe(response.saved_turn.assistant_text);
    expect(vi.mocked(apiFetch).mock.calls[0]![1]!.headers).toEqual({
      Prefer:"return=saved-turn", "X-Buddy-Saved-Discussion":"compact-v1", "X-Buddy-Loose-Ends":"1",
    });
    expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  },
);

it.each([
  ["unmarked", {...compactFixture(), schema:"dmb_agent_turn_response_v1"}],
  ["ambiguous", {...compactFixture(), answer:{text:"An unexpected copy"}}],
  ["different owner", {...compactFixture(), owner_scope:{owner_id:"other"}}],
  ["legacy mismatch", {...fixture(), answer:{text:"A different answer"}}],
])("recovers a %s terminal response by the original key", async (_name, response) => {
  vi.mocked(apiFetch).mockResolvedValueOnce(response);
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:"found", saved_turn:fixture().saved_turn});
  const {signal} = new AbortController();
  const reply = await discussionTransport(current,false)(delivery,signal,vi.fn());
  expect(reply.answer).toBe(fixture().saved_turn.assistant_text);
  expect(apiFetch).toHaveBeenCalledOnce();
  expect(getWorldTurnOutcome).toHaveBeenCalledExactlyOnceWith("w",key,conversation,{signal});
});

it.each(["applied","discarded"] as const)("requires a unique action receipt for %s on delivery and recovery",async state=>{
  const ordinary=fixture().saved_turn;
  const receipt={kind:"action",family:"plan_authoring",turn_id:turn,action_id:conversation};
  const settled={...ordinary,plan_review_state:state,attachments:[receipt]};
  expect(decodeDiscussion(delivery,settled).suggestion?.plan_review_state).toBe(state);
  for(const patch of [{attachments:[]},{attachments:[receipt,receipt]},
    {attachments:[{...receipt,turn_id:key}]},{attachments:[{...receipt,action_id:"bad"}]},
    {attachments:[{...receipt,family:"other"}]},{plan_suggestion_id:conversation},{plan_suggestion_basis:{}}]){
    const bad={...settled,...patch};
    vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:"found",saved_turn:bad});
    const recovered=await readDiscussion(delivery,current,new AbortController().signal);
    for(const reply of [decodeDiscussion(delivery,bad),recovered]){
      expect(reply?.answer).toBe(ordinary.assistant_text);
      expect(reply?.suggestion).toBeUndefined();
    }
  }
});

it.each(["lost","wrong terminal","wrong text"])("recovers a %s response only by exact key", async failure => {
  const response = fixture();
  if (failure === "lost") vi.mocked(apiFetch).mockRejectedValue(new Error("connection lost"));
  else vi.mocked(apiFetch).mockResolvedValue(failure === "wrong terminal" ? {...response,turn_id:"other"}
    : {...response, answer:{text:"Unverified"}});
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"found",saved_turn:response.saved_turn});
  const {signal} = new AbortController();
  const reply = await discussionTransport(current)(delivery,signal,vi.fn());
  expect(reply.answer).toBe(response.saved_turn.assistant_text);
  expect(getWorldTurnOutcome).toHaveBeenCalledWith("w",key,conversation,{signal});
  expect(apiFetch).toHaveBeenCalledTimes(1);
});

it("checks the exact retry parent after a lost stream without another submission",async()=>{
  const parent=crypto.randomUUID();
  const d={...delivery,baseline:{...baseline,retry_discussion:{turn_id:parent,revision:2}}};
  const {saved_turn}=fixture(d);
  const edge={root_id:parent,ordinal:1,predecessor_id:parent,successor_id:null};
  const context={world_id:"w",conversation_id:conversation,turn_id:turn,revision:3,eligible:false,reason:"existing_result",...edge};
  const child={...saved_turn,retry_lineage:edge,retry_context:context};
  vi.mocked(apiFetch).mockRejectedValue(new Error("lost"));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"found",saved_turn:child});
  const reply=await discussionTransport(current)(d,new AbortController().signal,vi.fn());
  expect(reply.retry_lineage).toEqual(edge);
  expect(JSON.parse(String(vi.mocked(apiFetch).mock.calls[0]![1]!.body))).not.toHaveProperty("authored_references");
  expect(getWorldTurnOutcome).toHaveBeenCalledOnce();
  expect(apiFetch).toHaveBeenCalledOnce();
  for (const bad of [{retry_context:null},{retry_context:{...context,revision:9}},
    {retry_lineage:{...edge,predecessor_id:key}},{retry_lineage:null}]) {
    expect(()=>decodeDiscussion(d,{...child,...bad})).toThrow();
    expect(decodeDiscussion(delivery,{...child,...bad}).answer).toEqual(child.assistant_text);
  }
  expect(()=>decodeDiscussion({...d,baseline:{...baseline,retry_discussion:{turn_id:key,revision:2}}},child)).toThrow();
});

it("refuses mismatched or incomplete receipts", () => {
  const {saved_turn:s} = fixture();
  for (const change of [{world_id:"other"},{conversation_id:turn},{client_thread_id:turn},{client_turn_id:turn},
      {user_text:"other"},{trace_ref:{turn_id:key}},{status:"unknown"},{revision:0},{sequence:0},{assistant_text:null},
      {provenance:{...s.provenance,surface_id:"build"}},{provenance:{...s.provenance,surface_instance_id:"foreign"}},
      {provenance:{...s.provenance,primary_work:{resolution:"resolved"}}},{graph_write_receipt:{}}])
    expect(() => decodeDiscussion(delivery,{...s,...change})).toThrow();
});

it("checks question identity, ownership, links and transitions on delivery and recovery",()=>{
  const {saved_turn:s}=fixture();
  const question={question_turn:turn,surfaces:["plan"],mode:"choose",prompt:"Who?",preview:"Watcher",
    consequence:"Link the watcher.",choices:[{name:"Elira",kind:"person",detail:"",key,
      view:{path:"/graph",parameter:"node",id:"elira"}}]};
  const reply={...s,user_question:question,provenance:{...s.provenance,capability_reply:true}};
  expect(decodeDiscussion(delivery,reply).user_question).toEqual(question);
  for (const change of [{provenance:s.provenance},{previous_question:"other"},{previous_question:turn},
      {user_question:{...question,question_turn:key}},{status:"failed"},{user_question:null},
      {user_question:{...question,choices:[{...question.choices[0],view:{path:"//elsewhere",parameter:"node",id:"x"}}]}},
      {saved_passage:{turn_id:key,document_id:conversation,title:"Watch"}}])
    expect(()=>decodeDiscussion(delivery,{...reply,...change})).toThrow();
  const answered={...delivery,baseline:{...baseline,question_answer:{question_turn:key,action:"cancel" as const}}};
  expect(()=>decodeDiscussion(answered,{...reply,previous_question:conversation})).toThrow();
});

it("rejects indistinguishable, mixed or incomplete saved sheet choices",()=>{
  const {saved_turn:s}=fixture();
  const choice={key,name:"Warden",kind:"saved sheet",detail:"",view:null};
  const other={...choice,key:conversation,name:"Wardens"};
  const question={question_turn:turn,surfaces:["workspace"],prompt:"Which sheet?",preview:"Two Wardens",
    consequence:"Choose a match.",mode:"choose",choices:[choice,other]};
  const response={...s,provenance:{...s.provenance,capability_reply:true},user_question:question};
  expect(decodeDiscussion(delivery,response).user_question).toEqual(question);
  for(const choices of [[choice],[choice,{...other,name:" WARDEN "}],[choice,{...other,kind:"person"}],
      [choice,{...other,view:{path:"/graph",parameter:"node",id:"other"}}]])
    expect(()=>decodeDiscussion(delivery,{...response,user_question:{...question,choices}})).toThrow();
});

const roster={turn_id:turn,document_id:conversation,scene_id:"scene:gate",encounter_id:key,
  revision:1,roster_count:8,outcome:"created"};

it("accepts distinct Pin and Track choices for the same Loose Ends opportunity", () => {
  const {saved_turn: saved} = fixture();
  const choice = {key, name:"Lantern at the gate", kind:"Pin to card", detail:"", view:null};
  const question = {
    question_turn:turn, mode:"choose", surfaces:["plan","play","workspace"],
    prompt:"Keep an idea?", preview:"The Gate", consequence:"Pin a private cue or track a ledger record.",
    choices:[choice, {...choice, key:conversation, kind:"Track in ledger"}],
  };
  const owner = {...saved, provenance:{...saved.provenance, capability_reply:true}};
  expect(decodeDiscussion(delivery, {...owner, user_question:question}).user_question).toEqual(question);
  expect(() => decodeDiscussion(delivery, {...owner, user_question:{...question,
    choices:[choice, {...choice, key:conversation}],
  }})).toThrow("Invalid saved question");
});

it("retains the exact Loose Ends action for Undo and rejects an unrelated result", () => {
  const {saved_turn: saved} = fixture();
  const owner = {...saved, assistant_text:"Pinned the lantern.", provenance:{...saved.provenance, capability_reply:true}};
  const effect = {turn_id:turn, effect_id:turn, title:"Lantern", action:"pin", playable_id:conversation,
    scene_id:"scene:gate", change:{before:null, after:owner.assistant_text}};
  const answered = {...delivery, baseline:{...baseline, question_answer:{question_turn:key, action:"select" as const,
    key:conversation}}};
  const reply = {...owner, saved_loose_end:effect, previous_question:key};
  expect(decodeDiscussion(answered, reply).saved_loose_end).toEqual(effect);
  expect(() => decodeDiscussion(answered, {...reply, previous_question:undefined})).toThrow("Missing question transition");
  for (const bad of [{effect_id:key}, {scene_id:null}, {action:"track"}, {change:{before:null,after:"Changed"}}]) {
    expect(() => decodeDiscussion(answered, {...reply,saved_loose_end:{...effect,...bad}})).toThrow("Invalid saved Loose Ends action");
  }
});

it("rejects wrong-turn, malformed and conflicting roster results",()=>{
  const {saved_turn:s}=fixture();
  const receipt={...s,provenance:{...s.provenance,capability_reply:true},prepared_roster:roster};
  for (const outcome of ["created","updated","reused"]) {
    const value={...roster,outcome};
    expect(decodeDiscussion(delivery,{...receipt,prepared_roster:value}).prepared_roster).toEqual(value);
  }
  for (const patch of [{turn_id:key},{scene_id:"other"},{document_id:"other"},{encounter_id:null},
      {roster_count:0},{roster_count:101},{roster_count:1.5},{revision:0},{outcome:"started"},{rows:[]}])
    expect(()=>decodeDiscussion(delivery,{...receipt,prepared_roster:{...roster,...patch}})).toThrow();
  for (const patch of [{provenance:s.provenance},{status:"failed"},{graph_write_receipt:{}},
      {saved_passage:{turn_id:turn,document_id:key,title:"Watch"}},{user_question:{}}])
    expect(()=>decodeDiscussion(delivery,{...receipt,...patch})).toThrow();
});

it.each(["effect","question","passage","roster"])("requires an answer transition on %s delivery and exact lookup",async kind=>{
  const {saved_turn:s}=fixture();
  const answered={...delivery,baseline:{...baseline,question_answer:{question_turn:key,action:"apply" as const}}};
  const receipt=kind==="effect" ? {...s,provenance:{...s.provenance,direct_graph_write:true,graph_write_root_turn_id:turn},
    graph_write_receipt:{node_id:"person",assertion_id:"edge"}} :
    {...s,provenance:{...s.provenance,capability_reply:true},...(kind==="roster" ? {prepared_roster:roster} : kind==="question" ?
      {user_question:{question_turn:turn,surfaces:["plan"],mode:"search",prompt:"Who?",preview:"Watcher",consequence:"",choices:[]}} :
      {saved_passage:{turn_id:turn,document_id:conversation,title:"Watch",change:{before:"Old",after:"New"}}})};
  expect(decodeDiscussion(answered,{...receipt,previous_question:key}).previous_question).toBe(key);
  expect(()=>decodeDiscussion(answered,receipt)).toThrow("Missing question transition");
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:"found",saved_turn:receipt});
  await expect(readDiscussion(answered,current,new AbortController().signal)).rejects.toThrow("Missing question transition");
  expect(apiFetch).not.toHaveBeenCalled();
});

it("refuses conflicting action receipts and unrelated operation roots",()=>{
  const {saved_turn:s}=fixture();
  const provenance={...s.provenance,direct_graph_write:true,graph_write_root_turn_id:turn};
  const graph_write_receipt={node_id:"person",assertion_id:"edge",change:{before:null,after:"A fact"}};
  const saved_passage={turn_id:key,document_id:conversation,title:"Watch",change:{before:"Old",after:"New"}};
  for(const value of [{graph_write_receipt},{graph_write_receipt,provenance,saved_passage},
      {graph_write_receipt,provenance:{...provenance,graph_write_root_turn_id:key}},
      {graph_write_receipt,provenance,status:"interrupted"},
      {saved_passage,provenance:{...s.provenance,capability_reply:true}}])
    expect(()=>decodeDiscussion(delivery,{...s,...value})).toThrow();
});

it("never posts when ownership changed and discards a late read", async () => {
  const scope = vi.fn().mockReturnValue(false);
  const {signal} = new AbortController();
  await expect(discussionTransport(scope)(delivery,signal,vi.fn())).rejects.toThrow();
  expect(apiFetch).not.toHaveBeenCalled();
  scope.mockReturnValueOnce(true);
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"found",saved_turn:fixture().saved_turn});
  await expect(readDiscussion(delivery,scope,signal)).rejects.toThrow();
});

it("does not inspect guest history", async () => {
  vi.mocked(guestBuildActive).mockReturnValue(true);
  await expect(discussionTransport(current)(delivery,new AbortController().signal,vi.fn())).rejects.toThrow();
  expect(apiFetch).not.toHaveBeenCalled();
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
});

it("leaves an unseen outcome uncertain without resending", async () => {
  vi.mocked(apiFetch).mockRejectedValue(new Error("connection lost"));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  const owner = createConversation("a","w",discussionTransport(current),1000);
  try {
    owner.bind(baseline);
    owner.accept(message.text,message.origin);
    await vi.waitFor(() => expect(owner.snapshot()[0]!.observation).toBe("uncertain"));
    expect(apiFetch).toHaveBeenCalledTimes(1);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
  } finally {
    owner.dispose();
  }
});

it("delivers from memory with both browser stores unavailable", async () => {
  vi.stubGlobal("localStorage", undefined);
  vi.stubGlobal("sessionStorage", undefined);
  const owner = createConversation("a","w",discussionTransport(current,false),1000);
  try {
    owner.bind(baseline);
    const accepted = owner.accept(message.text,message.origin)!;
    expect(owner.snapshot()[0]?.key).toBe(accepted);
    vi.mocked(apiFetch).mockResolvedValue(fixture({...delivery,message:{...message,key:accepted}}));
    await vi.waitFor(() => expect(owner.snapshot()[0]?.observation).toBe("settled"));
    expect(apiFetch).toHaveBeenCalledTimes(1);
    expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  } finally {
    owner.dispose();
    vi.unstubAllGlobals();
  }
});

it("rechecks the account at dispatch after credentials resolve", async () => {
  let active = true;
  const sent = vi.fn();
  vi.mocked(apiFetch).mockImplementationOnce(async (_path,_init,_decode,onDispatch) => {
    active = false;
    onDispatch!();
    sent();
    return fixture();
  });
  await expect(discussionTransport(() => active)(delivery,new AbortController().signal,vi.fn())).rejects.toThrow();
  expect(active).toBe(false);
  expect(sent).not.toHaveBeenCalled();
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
});

const sessions = new Set<ReturnType<typeof createRecoveringConversation>>();
it("a failed result refresh never holds the next Send or retries a settled effect",async()=>{
  const warn=vi.spyOn(console,"warn").mockImplementation(()=>{});
  const notify=vi.fn().mockImplementationOnce(()=>{throw new Error("Card unavailable");});
  const submit=vi.fn(async (d:Delivery)=>{
    const {saved_turn:s}=fixture(d);
    return decodeDiscussion(d,d.message.text==="First" ?
      {...s,provenance:{...s.provenance,capability_reply:true},prepared_roster:roster} :
      {...s,sequence:2,turn_id:key,trace_ref:{turn_id:key}});
  });
  const owner=createRecoveringConversation("a","w",current,1000,submit,notify);
  sessions.add(owner);
  try {
    owner.bind(baseline);
    owner.accept("First",message.origin);
    owner.accept("Next",message.origin);
    await vi.waitFor(()=>expect(owner.snapshot().map(r=>r.observation)).toEqual(["settled","settled"]));
    expect(submit).toHaveBeenCalledTimes(2);
    expect(notify).toHaveBeenCalledTimes(2);
    expect(warn).toHaveBeenCalledWith("Conversation result refresh failed.");
    expect(owner.snapshot()[0]?.saved?.prepared_roster).toEqual(roster);
  } finally { warn.mockRestore(); }
});

function session(scope = current) {
  const owner = createRecoveringConversation("a","w",scope,100);
  sessions.add(owner);
  return owner;
}
afterEach(() => {
  sessions.forEach(owner => owner.dispose());
  sessions.clear();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
});

function lostSend() {
  vi.mocked(apiFetch).mockImplementation(() => new Promise<never>(() => {}));
  vi.useFakeTimers();
}

function found(key:string) {
  return {status:"found",saved_turn:fixture({...delivery,message:{...message,key}}).saved_turn};
}

function disconnected() {
  vi.useFakeTimers({toFake:["Date","performance","setTimeout","clearTimeout"]});
  const submit = vi.fn().mockRejectedValue(new Error("Stream disconnected"));
  const owner = createRecoveringConversation("a","w",current,60_000,submit);
  sessions.add(owner);
  owner.bind(baseline);
  const sendKey = owner.accept(message.text,message.origin)!;
  return {sendKey,owner,submit};
}

function running(outcomeKey:string) {
  const outcome = found(outcomeKey);
  return {...outcome,saved_turn:{...outcome.saved_turn,status:"running",revision:2,assistant_text:null}};
}

it.each([[1455,1750],[4160,4250]])("recovers the exact pending Send once its reply saves at %i ms",async (commitsAt,observedAt) => {
  const {sendKey,owner,submit} = disconnected();
  const started = Date.now();
  vi.mocked(getWorldTurnOutcome).mockImplementation(async (_world,key) =>
    Date.now()-started >= commitsAt ? found(key) : running(key));
  await vi.advanceTimersByTimeAsync(observedAt-1);
  expect(owner.snapshot()[0]?.saved?.status).toBe("running");
  await vi.advanceTimersByTimeAsync(1);
  expect(owner.snapshot()[0]?.saved).toMatchObject({
    key:sendKey,turn,conversation,status:"completed",answer:"Make the flood a choice.",
  });
  expect(submit).toHaveBeenCalledOnce();
  expect(vi.mocked(getWorldTurnOutcome).mock.calls.every(([scope,lookup,destination]) =>
    scope === "w" && lookup === sendKey && destination === conversation)).toBe(true);
  const reads = vi.mocked(getWorldTurnOutcome).mock.calls.length;
  await vi.advanceTimersByTimeAsync(120_000);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(reads);
});

it.each(["unseen","foreign"] as const)("keeps normal backoff for a %s outcome",async outcome => {
  const {owner,submit} = disconnected();
  vi.mocked(getWorldTurnOutcome).mockImplementation(async (_world,key) => {
    if (outcome === "unseen") return {status:"unseen"};
    const response = running(key);
    return {...response,saved_turn:{...response.saved_turn,conversation_id:turn}};
  });
  await vi.advanceTimersByTimeAsync(2249);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
  await vi.advanceTimersByTimeAsync(1);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(2);
  expect(submit).toHaveBeenCalledOnce();
  expect(owner.snapshot()[0]?.saved).toBeUndefined();
});

it("keeps the regular backoff after the short pending window",async () => {
  const {submit} = disconnected();
  vi.mocked(getWorldTurnOutcome).mockImplementation(async (_world,key) => running(key));
  await vi.advanceTimersByTimeAsync(7249);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(11);
  await vi.advanceTimersByTimeAsync(1);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(12);
  await vi.advanceTimersByTimeAsync(3000);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(13);
  expect(submit).toHaveBeenCalledOnce();
});

it.each(["build","plan","play","workspace"] as const)("keeps %s intake available without persistence or a timely response",async surface => {
  lostSend();
  vi.stubGlobal("localStorage",undefined);
  const owner = session();
  owner.bind(baseline);
  const first = owner.accept(message.text,{...message.origin,surface})!;
  await vi.advanceTimersByTimeAsync(101);
  expect(owner.snapshot()[0]).toMatchObject({key:first,memoryOnly:true,observation:"uncertain"});
  owner.accept("Another idea?",message.origin);
  await vi.advanceTimersByTimeAsync(1);
  expect(apiFetch).toHaveBeenCalledTimes(2);
  expect(owner.snapshot()).toHaveLength(2);
});

it("checks a lost first send in two reloaded tabs without storing prose or replaying it",async () => {
  lostSend();
  const owner = session();
  owner.bind({...baseline,expected_active_conversation_id:null,expected_pointer_revision:3});
  const key = owner.accept(message.text,message.origin)!;
  await vi.advanceTimersByTimeAsync(101);
  expect(localStorage.length).toBe(1);
  const storageKey = localStorage.key(0)!;
  expect(localStorage.getItem(storageKey)).not.toContain(message.text);
  owner.dispose();
  const corrupt = storageKey.replace(key,turn);
  localStorage.setItem(corrupt,"{");
  vi.mocked(getWorldTurnOutcome).mockResolvedValue(found(key));
  const tabs = [session(),session()];
  tabs.forEach((tab,index) => tab.bind({...baseline,expected_pointer_revision:4+index*2}));
  await vi.advanceTimersByTimeAsync(751);
  for (const tab of tabs) {
    expect(tab.snapshot()).toHaveLength(1);
    expect(tab.snapshot()[0]).toMatchObject({key,observation:"settled",text:message.text});
  }
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(2);
  expect(apiFetch).toHaveBeenCalledTimes(1);
  expect(localStorage.getItem(storageKey)).toBeNull();
  expect(localStorage.getItem(corrupt)).toBe("{");
});

it("bounds stalled reads, separates unseen and inaccessible, and retires only matching bytes",async () => {
  lostSend();
  const owner = session();
  owner.bind(baseline);
  const key = owner.accept(message.text,message.origin)!;
  vi.mocked(getWorldTurnOutcome).mockImplementationOnce(() => new Promise<never>(() => {}))
    .mockResolvedValueOnce({status:"unseen"}).mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValueOnce(found(key));
  await vi.advanceTimersByTimeAsync(951);
  expect(owner.snapshot()[0]?.recovery).toBe("timeout");
  await owner.check(key);
  expect(owner.snapshot()[0]?.recovery).toBe("unseen");
  await owner.check(key);
  expect(owner.snapshot()[0]?.recovery).toBe("inaccessible");
  const slot = localStorage.key(0)!;
  localStorage.setItem(slot,"replacement");
  await owner.check(key);
  expect(owner.snapshot()[0]?.observation).toBe("settled");
  expect(localStorage.getItem(slot)).toBe("replacement");
  await vi.advanceTimersByTimeAsync(5000);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(4);
  expect(apiFetch).toHaveBeenCalledTimes(1);
});

it("isolates a different conversation and discards a read after account retirement",async () => {
  lostSend();
  let active = true;
  const owner = session(() => active);
  owner.bind(baseline);
  const key = owner.accept(message.text,message.origin)!;
  await vi.advanceTimersByTimeAsync(101);
  const other = session();
  other.bind({...baseline,expected_active_conversation_id:turn});
  vi.mocked(getWorldTurnOutcome).mockImplementationOnce(async () => {
    active = false;
    return found(key);
  });
  await vi.advanceTimersByTimeAsync(1000);
  expect(owner.snapshot()[0]?.observation).toBe("uncertain");
  expect(other.snapshot()).toEqual([]);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
  expect(localStorage.length).toBe(1);
});

it("reserves the empty pointer on reload and verifies the first assignment before a queued follow-up",async () => {
  lostSend();
  const empty = {expected_active_conversation_id:null,expected_pointer_revision:3};
  const first = session();
  first.bind(empty);
  const key = first.accept(message.text,message.origin)!;
  await vi.advanceTimersByTimeAsync(1);
  first.dispose();
  const tab = session();
  const next = tab.accept("Follow up",message.origin);
  tab.bind(empty);
  vi.mocked(getWorldTurnOutcome).mockResolvedValue(found(key));
  type Page = Awaited<ReturnType<typeof authenticatedApiFetch>>;
  const page=(revision:number,sequence=2)=>({response:Response.json({schema:"dmb_active_conversation_selection_v1",
    world_id:"w",active_conversation_id:conversation,pointer_revision:revision,next_turn_sequence:sequence})}) as Page;
  let late!:(page:Page) => void;
  vi.mocked(authenticatedApiFetch).mockImplementationOnce(() => new Promise<Page>(resolve => { late = resolve; }))
    .mockResolvedValueOnce(page(8)).mockResolvedValueOnce(page(4,1)).mockResolvedValueOnce(page(4));
  await vi.advanceTimersByTimeAsync(851);
  late(page(4));
  await vi.advanceTimersByTimeAsync(1);
  await tab.check(key);
  expect(authenticatedApiFetch).toHaveBeenCalledTimes(2);
  await tab.check(key);
  expect(authenticatedApiFetch).toHaveBeenCalledTimes(3);
  expect(apiFetch).toHaveBeenCalledTimes(1);
  expect(tab.snapshot().find(row => row.key === key)).toMatchObject({text:"",lookupOnly:true,recovery:"inaccessible"});
  await tab.check(key);
  expect(tab.snapshot().find(row => row.key === key)).toMatchObject({text:message.text,observation:"settled"});
  expect(apiFetch).toHaveBeenCalledTimes(2);
  expect(JSON.parse(String(vi.mocked(apiFetch).mock.calls[1]![1]?.body))).toMatchObject({
    turn_id:next,conversation_baseline:{expected_active_conversation_id:conversation,expected_pointer_revision:4},
  });
});

it.each(["during polling","after pause","after a failed manual check"])("finds a late first reservation %s when the second send lost the race",async mode=>{
  lostSend();
  const owner=session();
  owner.bind({expected_active_conversation_id:null,expected_pointer_revision:3});
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  const first=owner.accept("First",message.origin)!;
  let raced=false;
  let visible=false;
  vi.mocked(authenticatedApiFetch).mockImplementation(async url=>{
    const key=new URL(String(url),"https://buddy.test").searchParams.get("first_turn_id");
    return {response:Response.json({schema:"dmb_active_conversation_selection_v1",world_id:"w",
      active_conversation_id:raced ? conversation : null,pointer_revision:raced ? 4 : 3,
      next_turn_sequence:1,...(visible && key===first && {reserved_by:first})})} as Awaited<ReturnType<typeof authenticatedApiFetch>>;
  });
  await vi.advanceTimersByTimeAsync(900);
  const second=owner.accept("Second",message.origin)!;
  await vi.advanceTimersByTimeAsync(101);
  expect(apiFetch).toHaveBeenCalledTimes(2);
  raced=true;
  visible=mode==="during polling";
  await vi.advanceTimersByTimeAsync(200_000);
  if (!visible) {
    expect(owner.snapshot().map(row=>row.recovery)).toEqual(["paused","paused"]);
    expect(owner.pointer()?.expected_active_conversation_id).toBeNull();
    if (mode==="after a failed manual check") {
      vi.mocked(getWorldTurnOutcome).mockRejectedValueOnce(new Error("Offline"));
      await owner.check(first);
      expect(owner.snapshot()[0]?.recovery).toBe("inaccessible");
    }
    visible=true;
  } else expect(owner.pointer()?.expected_active_conversation_id).toBe(conversation);
  const third=owner.accept("Third",message.origin)!;
  await vi.advanceTimersByTimeAsync(1);
  const requests=vi.mocked(apiFetch).mock.calls.map(([,init])=>JSON.parse(String(init?.body)));
  expect(requests.map(row=>row.turn_id)).toEqual([first,second,third]);
  expect(requests[2].conversation_baseline).toMatchObject({
    expected_active_conversation_id:conversation,expected_pointer_revision:4});
});

it("keeps an inspectable status after exhausting reload checks and replaces it in place",async () => {
  lostSend();
  const original = session();
  original.bind(baseline);
  const key = original.accept(message.text,message.origin)!;
  await vi.advanceTimersByTimeAsync(1);
  original.dispose();
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  const tab = session();
  tab.bind(baseline);
  await vi.advanceTimersByTimeAsync(200000);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(12);
  expect(tab.snapshot()).toMatchObject([{key,text:"",lookupOnly:true,recovery:"paused"}]);
  vi.mocked(getWorldTurnOutcome).mockResolvedValue(found(key));
  await tab.check(key);
  expect(tab.snapshot()).toMatchObject([{key,text:message.text,observation:"settled"}]);
  expect(apiFetch).toHaveBeenCalledTimes(1);
});

it("keeps an unknown first assignment off unrelated transcripts until its thread reopens",async () => {
  lostSend();
  const first = session();
  first.bind({expected_active_conversation_id:null,expected_pointer_revision:0});
  const key = first.accept(message.text,message.origin)!;
  await vi.advanceTimersByTimeAsync(1);
  first.dispose();
  vi.mocked(getWorldTurnOutcome).mockResolvedValue(found(key));
  const other = session();
  other.bind({...baseline,expected_active_conversation_id:turn});
  expect(other.snapshot()).toEqual([]);
  await vi.advanceTimersByTimeAsync(5000);
  expect(other.snapshot()).toEqual([]);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
  expect(localStorage.length).toBe(1);
  const reopened = session();
  reopened.bind({...baseline,expected_pointer_revision:5});
  await vi.advanceTimersByTimeAsync(751);
  expect(reopened.snapshot()).toMatchObject([{key,text:message.text,observation:"settled"}]);
  expect(localStorage.length).toBe(0);
  expect(apiFetch).toHaveBeenCalledTimes(1);
});

it.each(["read","skipped","retired","changed","throws","wrong instance","wrong world","aborted","late","denied","edit","oversize","out of order","ready"] as const)(
  "keeps draft capability separate from delivery when %s", async scenario => {
    let mounted = scenario !== "retired";
    const snapshot = {title:"Private",text:"Never on intake",selection:"",truncated:false};
    const reader = {current:vi.fn(() => mounted),read:vi.fn(() => {
      if (scenario === "throws") throw new Error("Editor gone");
      if (scenario === "changed") mounted = false;
      if (scenario === "edit") return {...snapshot,requested_change:"append"};
      if (scenario === "oversize") return {...snapshot,text:"a".repeat(8001)};
      return {...snapshot,unrelated:"not shared"};
    })};
    const abort = new AbortController();
    const sent:unknown[] = [];
    const binding = {request_id:conversation,turn_id:turn,attempt:1,surface_id:"plan",
      instance_id:scenario === "wrong instance" ? "other" : "prep"};
    vi.mocked(apiFetch).mockImplementation(async (path,init,decode,onDispatch) => {
      if (path.endsWith("/draft-reply")) {
        expect(path).toBe("/api/live/agent/worlds/w/conversation/draft-reply");
        if (scenario === "late") mounted = false;
        onDispatch!();
        sent.push(JSON.parse(String(init?.body)));
        if (scenario === "denied") throw new Error("Access expired");
        return undefined;
      }
      expect(reader.read).not.toHaveBeenCalled();
      expect(init?.headers).toMatchObject({"X-Buddy-Draft-Stream":"1"});
      expect(String(init?.body)).not.toContain("Private");
      onDispatch!();
      const request = {...binding,world_id:scenario === "wrong world" ? "other" : "w",kind:"draft_requested"};
      const before = scenario === "out of order" ? [{kind:"reply_text",text:"early",sequence:1},{kind:"reply_context_ready"}]
        : scenario === "ready" ? [{kind:"reply_context_ready"}] : [];
      const frames = [...before,...(scenario === "skipped" ? [] : [request,request]),{kind:"result",response:fixture()}];
      const data = frames.map(frame=>"data: "+JSON.stringify({schema:"dmb_build_turn_stream_v1",
        client_turn_id:key,...frame})+"\n\n").join("");
      if (scenario === "aborted") abort.abort();
      return decode!(new Response(data,{headers:{"Content-Type":"text/event-stream"}}),()=>{});
    });
    const response = discussionTransport(current)({...delivery,draftReader:reader},abort.signal,vi.fn());
    if (scenario === "aborted") await expect(response).rejects.toThrow();
    else expect((await response).answer).toBe(fixture().saved_turn.assistant_text);
    const skipped = ["skipped","wrong instance","wrong world","aborted","out of order","ready"].includes(scenario);
    expect(reader.read).toHaveBeenCalledTimes(skipped || scenario === "retired" ? 0 : 1);
    expect(sent).toEqual(skipped || scenario === "late" ? [] : [{...binding,client_turn_id:key,
      draft:["read","denied"].includes(scenario) ? snapshot : null}]);
    expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  });

it("retires a draft awaiting session authorization before the first preview", async () => {
  let delayed: (()=>void) | undefined;
  let dispatched = false;
  const reader = {current:()=>true,read:()=>({title:"",text:"Private",selection:"",truncated:false})};
  vi.mocked(apiFetch).mockImplementation(async (path,_init,decode,onDispatch) => {
    if (path.endsWith("/draft-reply")) {
      delayed = () => { onDispatch!(); dispatched = true; };
      return undefined;
    }
    const data = [{kind:"draft_requested",world_id:"w",surface_id:"plan",instance_id:"prep",
      request_id:conversation,turn_id:turn,attempt:1},{kind:"reply_context_ready"},
      {kind:"reply_text",sequence:1,text:"Answer"},{kind:"result",response:fixture()}]
      .map(frame=>"data: "+JSON.stringify({schema:"dmb_build_turn_stream_v1",client_turn_id:key,...frame})+"\n\n").join("");
    return decode!(new Response(data,{headers:{"Content-Type":"text/event-stream"}}),()=>{});
  });
  const preview = vi.fn(() => delayed!());
  await discussionTransport(current)({...delivery,draftReader:reader},new AbortController().signal,preview);
  expect(preview).toHaveBeenCalledOnce();
  expect(delayed).toBeDefined();
  expect(dispatched).toBe(false);
});

it("binds the document to a single completed owner result",()=>{
  const s=fixture().saved_turn;
  const link={turn_id:turn,document_id:conversation,work_revision_id:key,title:"Session 32",
    change:{before:null,after:"Session 32 · revision 1"}};
  const saved={...s,provenance:{...s.provenance,capability_reply:true},saved_document:link};
  expect(decodeDiscussion(delivery,saved).saved_document).toEqual(link);
  for(const patch of [{turn_id:key},{document_id:"bad"},{work_revision_id:null},{title:" "},{change:{}},{url:"other"}])
    expect(()=>decodeDiscussion(delivery,{...saved,saved_document:{...link,...patch}})).toThrow();
  for(const patch of [{provenance:s.provenance},{status:"failed"},{saved_passage:{}},{prepared_roster:{}},
    {user_question:{}},{graph_write_receipt:{}}])
    expect(()=>decodeDiscussion(delivery,{...saved,...patch})).toThrow();
});

it("accepts bound campaign or separate-copy choices without relaxing sheet checks",()=>{
  const {saved_turn:s}=fixture();
  const one={key,name:"C2",kind:"Campaign",detail:"",view:null};
  const two={...one,key:conversation,name:"C20",kind:"Create separate copy",detail:"1 existing"};
  const response=(choices:unknown[])=>({...s,provenance:{...s.provenance,capability_reply:true},
    user_question:{question_turn:turn,surfaces:["workspace"],prompt:"Which campaign?",preview:"Session 32",
      consequence:"Save a new page.",mode:"choose",choices}});
  for (const choices of [[one],[two],[one,two]])
    expect(decodeDiscussion(delivery,response(choices)).user_question?.choices).toEqual(choices);
  for (const choices of [[{...two,detail:""}],[one,{...two,kind:"saved sheet",detail:""}]])
    expect(()=>decodeDiscussion(delivery,response(choices))).toThrow();
});

it("rejects a mismatched chat Undo before editor notification",()=>{
  const s=fixture().saved_turn;
  const reversal={turn_id:turn,original:key,document_id:conversation,inverse:{operation_id:key,receipt:"restored"}};
  const saved={...s,provenance:{...s.provenance,capability_reply:true},document_reversal:reversal};
  expect(decodeDiscussion(delivery,saved).document_reversal).toEqual(reversal);
  const answered={...delivery,baseline:{...baseline,question_answer:{question_turn:key,action:"cancel" as const}}};
  expect(()=>decodeDiscussion(answered,saved)).toThrow();
  for (const patch of [{original:turn},{turn_id:key},{inverse:{}},{document_id:""},{unexpected:true}])
    expect(()=>decodeDiscussion(delivery,{...saved,document_reversal:{...reversal,...patch}})).toThrow();
  expect(()=>decodeDiscussion(delivery,{...saved,saved_document:{}})).toThrow();
});

it("accepts draft edits only with separate producer and edit identities",()=>{
  const s=fixture().saved_turn;
  const link={kind:"chat_draft",turn_id:turn,producer_turn_id:key,draft_number:2,revision:5,
    change:{before:"Draft 2 · revision 3",after:"Draft 2 · revision 5"}};
  const saved={...s,provenance:{...s.provenance,capability_reply:true},saved_document:link};
  expect(decodeDiscussion(delivery,saved).saved_document).toEqual(link);
  for(const patch of [{turn_id:key},{producer_turn_id:turn},{draft_number:0},{revision:2},{kind:"page"},
    {document_id:conversation},{change:{before:null,after:"New"}}])
    expect(()=>decodeDiscussion(delivery,{...saved,saved_document:{...link,...patch}})).toThrow();
});

it("binds saved Play fields to the original completed turn without private restoration text",()=>{
  const s=fixture().saved_turn;
  const link={kind:"play_field",turn_id:turn,run_id:key,field:"scene_note",scene_id:"scene:gate",
    run_revision:2,review_revision:0,change:{before:"Notes 1",after:"Notes 2"}};
  const saved={...s,provenance:{...s.provenance,capability_reply:true},saved_document:link};
  expect(decodeDiscussion(delivery,saved).saved_document).toEqual(link);
  const review={...link,field:"closing_reflections",scene_id:null,review_revision:2};
  expect(decodeDiscussion(delivery,{...saved,saved_document:review}).saved_document).toEqual(review);
  for(const patch of [{turn_id:key},{scene_id:null},{run_revision:0},{review_revision:-1},{original:"Private"},
    {field:"closing_reflections"},{...review,review_revision:1},{scene_id:"beat:gate"}])
    expect(()=>decodeDiscussion(delivery,{...saved,saved_document:{...link,...patch}})).toThrow();
});

it("accepts only the Combat note coordinates from the completed turn",()=>{
  const s=fixture().saved_turn;
  const link={kind:"combat_note",turn_id:turn,encounter_id:key,participant_id:"east",field:"notes",
    revision:2,change:{before:"Notes 1",after:"Notes 2"}};
  const saved={...s,provenance:{...s.provenance,capability_reply:true},saved_document:link};
  expect(decodeDiscussion(delivery,saved).saved_document).toEqual(link);
  for(const patch of [{turn_id:key},{participant_id:""},{revision:1},{field:"hp"},{original:"Private"},{encounter_id:"x"}])
    expect(()=>decodeDiscussion(delivery,{...saved,saved_document:{...link,...patch}})).toThrow();
});
