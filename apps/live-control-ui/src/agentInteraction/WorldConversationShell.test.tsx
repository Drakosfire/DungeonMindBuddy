import {usePublishLineup} from "./savedLineup";
import {watchDocumentReceipts} from "./documentReceipt";
import userEvent from "@testing-library/user-event";
import {webcrypto} from "node:crypto";
import {Editor} from "@tiptap/core";
import {createBuildComposeBridge,type BuildComposeBridge} from "../buildSurface/buildComposeBridge";
import {DEFAULT_MARKDOWN_EDITOR_EXTENSIONS} from "../tiptap/MarkdownEditorCore";
import {markdownToTiptapDoc} from "../tiptap/markdown/markdownToTiptap";
import {PAGE_COMPOSER_EXTENSIONS} from "../tiptap/pageComposer/PageRow";
import {hydratePresentation,projectPresentation} from "../tiptap/pageComposer/presentation";
import {capturePlanPlacementCatalog} from "../planSurface/agentEdit/planPlacementCatalog";
import {captureWorldPlanAuthoringTarget,freezeComposedPlanAuthoring,type WorldPlanEditBridge} from "../planSurface/agentEdit/planAgentEditProposal";
import {worldTurnIdempotencyKey} from "../shared/worldTurnIdempotencyKey";
import {authoredFixture} from "../test/adventureSuggestionFixture";
import {CardCombatLink,refreshCardEncounter} from "../combat/CardCombatLink";
import * as templates from "../combat/sceneTemplatesApi";
import {DocumentConversationDock} from "../planSurface/components/PlanConversationDockAdapter";
import {useAgentInteraction} from "./useAgentInteraction";
import {composerDraftStorageKey,ConversationComposerDraftProvider,useBindComposerDraft} from "./conversationComposerDrafts";
import {PlanConnectedPageContinuation} from "../shared/PlanConnectedPageContinuation";
import type {ConnectedPageOperation} from "../api/connectedPageApi";
import {WorldReplyTrace} from "./WorldReplyTrace";
import {registerWorkspace} from "./WorldConversationSession";
import {StrictMode,useLayoutEffect,useMemo} from "react";
import {act,cleanup,fireEvent,render,screen,waitFor,within} from "@testing-library/react";
import {afterEach,beforeEach,expect,it,vi} from "vitest";
import {SelectedWorldProvider} from "../selectedWorld/SelectedWorldContext";
import {BuddyApp} from "../BuddyApp";
import {WorldConversationHost} from "./WorldConversationHost";
import {ConversationWorldAccess} from "./ConversationWorldAccess";
import {WorldWorkspaceLayout} from "../LocalWorkspace";
import type {AppRouteKey} from "../chrome/appChromeConfig";
import {RegisteredWorldConversation,WorldPlanConversationRegistration,WorldRegistrationProvider,
  usePublishWorldBuildConversation,usePublishWorldPlayConversation} from "./WorldAgentConversation";
import {useWorkingTarget} from "./workingTarget";
import type {DiscussionRequest} from "../api/buildConstructionStream";
import {nativeTextDigest} from "../shared/nativeStatementAnswerProtocol";
import {savedCitationPreviewFixture} from "../test/savedCitationPreviewFixture";
import {listWorkspaceDocuments,getWorldAgentConversationHistory,inspectNativeGraph,getNativeGraphObjects,getNativeSourceCatalog,listWorldContainers,getWorkspaceDocumentAny,getHostedWorldContainer,LiveApiError,apiFetch,authenticatedApiFetch,getAgentNativeBodyExcerpt,getWorldAgentTurnContextTrace,getWorldTurnOutcome,postWorldAgentNewConversation} from "../api/liveApi";

const scope = vi.hoisted(() => ({subject:"gm",world:"world",routing:false,operator:false}));
vi.mock("../auth/HostedAuthGate",async original => ({
  ...await original<typeof import("../auth/HostedAuthGate")>(),
  useHostedAuthStatus:()=>scope.operator ? {status:"local_operator",subject:null} : {status:"authenticated",subject:scope.subject},
}));
vi.mock("../selectedWorld/SelectedWorldContext",async original=>{
  const actual=await original<typeof import("../selectedWorld/SelectedWorldContext")>();
  const managed=()=>({kind:"managed",worldId:scope.world,name:"Test World",documentId:null,graphStatus:"inactive"});
  return {...actual,
    useSelectedWorldAdmission:()=>scope.routing ? actual.useSelectedWorldAdmission() : managed(),
    useSelectedWorld:()=>scope.routing ? actual.useSelectedWorld() : managed(),
  };
});
vi.mock("../api/liveApi",async original => ({
  ...await original<typeof import("../api/liveApi")>(),
  listWorkspaceDocuments:vi.fn(),getWorldAgentConversationHistory:vi.fn(),inspectNativeGraph:vi.fn(),getNativeGraphObjects:vi.fn(),getNativeSourceCatalog:vi.fn(),listWorldContainers:vi.fn(),getWorkspaceDocumentAny:vi.fn(),getHostedWorldContainer:vi.fn(),apiFetch:vi.fn(),authenticatedApiFetch:vi.fn(),getAgentNativeBodyExcerpt:vi.fn(),getWorldAgentTurnContextTrace:vi.fn(),getWorldTurnOutcome:vi.fn(),postWorldAgentNewConversation:vi.fn(),
}));

let libraryLoad:Promise<void>|undefined;
vi.mock("./ConversationLibrary",async original=>{
  await libraryLoad;
  return original<typeof import("./ConversationLibrary")>();
});

const thread = "718d230c-1c12-4795-b4ab-8ef21ef13612";
const textBetween = vi.fn(()=>"Private editor text");
const editor = {isEditable:true,on:vi.fn(),off:vi.fn(),state:{selection:{from:0,to:1},
  doc:{content:{size:19},textBetween}}} as unknown as import("@tiptap/core").Editor;
function Build({target}:{target:ReturnType<typeof useWorkingTarget>}) {
  usePublishWorldBuildConversation(null,undefined,null,target,"private-build");
  return null;
}
function Run() {
  usePublishWorldPlayConversation({worldId:scope.world,runId:"run",runRevision:2,beatId:"beat",
    sceneId:"scene",surfaceInstanceId:"private-run"});
  return null;
}
function Document({surface,editable}:{surface:"build"|"plan";editable:boolean}) {
  const target = useWorkingTarget({surface,worldId:scope.world,localId:"private-"+surface,
    generation:1,editable,editor,title:"Secret",populated:true,documentId:null,revision:null,dirty:true});
  if (surface === "build") return <Build target={target}/>;
  return <WorldPlanConversationRegistration worldId={scope.world} worldName="Test World"
    documentId={null} revision={null} surfaceInstanceId="private-plan" readWorkingTarget={target}
    editBridge={null} draftGeneration={1} selectionGeneration={0}
    savedDirty={false} pageReady={editable} saveInFlight={false}/>;
}
function shell(route:"plan"|"build"|"play",admitted=true,editable=true) {
  return <StrictMode><WorldWorkspaceLayout route={route} pageAdmitted={admitted} Conversation={RegisteredWorldConversation}>
    {admitted && (route === "play" ? <Run/> : <Document surface={route} editable={editable}/>)}
  </WorldWorkspaceLayout></StrictMode>;
}

const requests:DiscussionRequest[] = [];
const saved:Record<string,unknown>[] = [];
const history = vi.mocked(authenticatedApiFetch);
const choiceKey="718d230c-1c12-4795-b4ab-8ef21ef13614";
let effect:"editFirst"|"editSecond"|"unplaced"|"accent"|"bad-accent"|"drafts"|"sheet"|"foreign-sheet"|"roster"|"graph"|"passage"|"document"|"undoDocument"|"choice"|"search"|"preview"|undefined;
let cited:Awaited<ReturnType<typeof savedCitationPreviewFixture>>|undefined;
let nextSuggestion:ReturnType<typeof authoredFixture>|undefined;
let nextBuild:{turn:string;action:string}|undefined;
let loseTerminal = false;
let barrier:Promise<void> | undefined;
let requestDraft:Promise<void> | undefined;
let requestAuthoring:Record<string,unknown>|undefined;
let requestReceipt: (()=>Promise<void>)|undefined;
const receipts:unknown[]=[];
const drafts:unknown[] = [];
beforeEach(()=>{
  cited=undefined;
  nextSuggestion=nextBuild=undefined;
  loseTerminal=false;
  effect=undefined;
  scope.routing=false;
  scope.operator=false;
  scope.world="world";
  scope.subject="gm";
  barrier=requestDraft=undefined;
  drafts.length=0;
  receipts.length=0;
  requestAuthoring=requestReceipt=undefined;
  let active=thread, revision=3;
  vi.mocked(postWorldAgentNewConversation).mockImplementation(async ()=>{
    active=crypto.randomUUID();
    revision++;
    saved.length=0;
    return {schema:"dmb_agent_new_conversation_response_v1",world_id:scope.world,conversation_id:active,
      active_conversation_id:active,pointer_revision:revision};
  });
  history.mockImplementation(async url => ({response:Response.json(String(url).includes("view=selection")
    ? {...head,active_conversation_id:active,pointer_revision:revision,next_turn_sequence:saved.length+1}
    : {
    schema:"dmb_active_conversation_messages_v5",world_id:scope.world,conversation_state:"active",
    active_conversation_id:active,conversation_id:active,pointer_revision:revision,messages:saved,next_before_sequence:null,
  })}) as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  vi.mocked(apiFetch).mockImplementation(async (url,init,decode,dispatch)=>{
    if (String(url).endsWith("/conversation/draft-reply")) {
      dispatch!();
      const body=JSON.parse(String(init?.body));
      if(body.purpose==="saved_scene" || body.purpose==="plan_authoring" || body.purpose==="build_authoring") receipts.push(body);
      drafts.push(body.draft);
      return;
    }
    if (url !== "/api/live/agent/turn") throw new Error(String(url));
    const request:DiscussionRequest = JSON.parse(String(init?.body));
    requests.push(request);
    dispatch!();
    const {turn_id:key,surface,message} = request;
    const thread = active;
    const offer=nextSuggestion;
    nextSuggestion=undefined;
    const build=nextBuild;
    nextBuild=undefined;
    const turn_id = build?.turn ?? offer?.origin.turn_id ?? crypto.randomUUID();
    const answer = build ? "The suggestion is ready." : offer?.replacement_markdown ?? cited?.answer ?? "Reply " + requests.length;
    const row = {turn_id,citation_preview:cited?.preview ?? null,user_text:message,assistant_text:answer,sequence:requests.length,
      idempotency_key:crypto.randomUUID(),revision:2,status:"completed",provenance:{
        world_id:scope.world,surface_id:surface.surface_id,surface_instance_id:surface.instance_id,
        surface_resolution:"resolved",primary_work:{resolution:"absent"}}};
    if (build) Object.assign(row,{idempotency_key:build.action,revision:4,
      build_suggestion_id:build.action,build_suggestion_basis:request.origin_work?.work});
    if (offer) Object.assign(row,{idempotency_key:offer.origin.idempotency_key,revision:3,
      plan_suggestion_id:offer.origin.action_id,plan_suggestion_basis:offer.origin.basis});
    if (effect==="sheet" || effect==="foreign-sheet") {
      Object.assign(row,{saved_statblocks:[{name:"Ironhide Brute",draft_id:choiceKey,revision_id:"rev_317",
        world_id:effect==="sheet"?scope.world:"other"}]});
    } else if (effect==="graph") {
      Object.assign(row.provenance,{direct_graph_write:true,graph_write_root_turn_id:turn_id});
      Object.assign(row,{graph_write_receipt:{node_id:"person",assertion_id:"fact",
        change:{before:null,after:"Elira watches the tower."}}});
    } else if (effect==="roster") {
      Object.assign(row.provenance,{capability_reply:true});
      Object.assign(row,{prepared_roster:{turn_id,document_id:thread,scene_id:"scene:gate",
        encounter_id:choiceKey,revision:1,roster_count:8,outcome:"created"}});
    } else if (effect==="editFirst" || effect==="editSecond") {
      const n=effect==="editFirst"?1:2;
      Object.assign(row.provenance,{capability_reply:true});
      Object.assign(row,{saved_document:{kind:"chat_draft",turn_id,producer_turn_id:saved[0].turn_id,
        draft_number:n,revision:n+2,change:{before:"Earlier",after:"Later"}}});
    } else if (effect==="undoDocument") {
      Object.assign(row.provenance,{capability_reply:true});
      Object.assign(row,{document_reversal:{turn_id,original:saved[0].turn_id,document_id:thread,
        inverse:{operation_id:crypto.randomUUID(),receipt:crypto.randomUUID()}}});
    } else if (effect==="document") {
      Object.assign(row.provenance,{capability_reply:true});
      Object.assign(row,{saved_document:{turn_id,document_id:thread,work_revision_id:choiceKey,title:"Session 32",
        change:{before:"Session 32 · revision 1",after:"Session 32 · revision 2"}}});
    } else if (effect==="passage") {
      Object.assign(row.provenance,{capability_reply:true});
      Object.assign(row,{saved_passage:{turn_id,document_id:thread,title:"Watch",
        change:{before:"The watch is gone.",after:"Elira watches the tower."}}});
    }
    const answerTo=request.conversation_baseline.question_answer?.question_turn;
    if (answerTo) {
      Object.assign(row.provenance,{capability_reply:true});
      for (const item of saved) if(item.turn_id===answerTo) delete item.user_question;
    }
    if(effect==="choice" || effect==="search" || effect==="preview") {
      Object.assign(row.provenance,{capability_reply:true});
      Object.assign(row,{user_question:{surfaces:["build","plan","index"],question_turn:turn_id,
        mode:effect==="choice"?"choose":effect,prompt:"Which watcher?",preview:"Watcher of the tower",
        consequence:effect==="search"?"":"Save the relationship.",
        choices:effect==="choice"?[{key:choiceKey,name:"Elira Vale",kind:"person",detail:"",
          view:{path:"/graph",parameter:"node",id:"person"}}]:[]}});
    }
    if (effect==="unplaced" || effect==="document" || effect==="passage") Object.assign(row,{build_chat_only:true});
    if (effect==="accent" || effect==="bad-accent")
      Object.assign(row,{accent_preview:effect==="accent"?"sky":"invalid"});
    const chatDrafts=effect==="drafts";
    if (chatDrafts) Object.assign(row,{conversation_draft_count:2});
    const response = {turn_id:key,client_thread_id:key,owner_scope:{owner_id:scope.world},surface,
      conversation:{conversation_id:thread},answer:{text:answer},saved_turn:{...row,...(answerTo?{previous_question:answerTo}:{}),
        schema:"dmb_saved_turn_v1",client_thread_id:key,client_turn_id:key,world_id:scope.world,
        conversation_id:thread,trace_ref:{turn_id},attachments:offer?[{turn_id,kind:"action",family:"plan_authoring",
          action_id:offer.origin.action_id}]:build?[{turn_id,kind:"action",family:"build_authoring",action_id:build.action}]:chatDrafts?[{turn_id,kind:"action",family:"chat_drafts",draft_count:2}]:[]}};
    if (request.authored_references) Object.assign(response.saved_turn,{attachments:[
      ...response.saved_turn.attachments,{kind:"authored_references",value:request.authored_references}]});
    const stream = new ReadableStream<Uint8Array>({async start(controller) {
      const emit = (event:object) => controller.enqueue(new TextEncoder().encode("data: "+JSON.stringify({
        schema:"dmb_build_turn_stream_v1",client_turn_id:key,...event})+"\n\n"));
      if (requestDraft) {
        await requestDraft;
        emit({kind:"draft_requested",world_id:request.owner_scope.world_id,turn_id,attempt:1,
          request_id:crypto.randomUUID(),...surface,...(requestAuthoring ? {
            idempotency_key:await worldTurnIdempotencyKey(scope.world,key),...requestAuthoring}:requestReceipt && {purpose:"saved_scene"})});
        if (requestReceipt) await requestReceipt();
      }
      emit({kind:"reply_context_ready"});
      if(!offer) emit({kind:"reply_text",sequence:1,text:answer});
      if (barrier) await barrier;
      saved.push({...row,reply_object:null,authored_references:request.authored_references??null});
      if (loseTerminal) {
        loseTerminal=false;
        vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:"found",saved_turn:response.saved_turn});
      } else emit({kind:"result",response});
      controller.close();
    }});
    return decode!(new Response(stream,{headers:{"Content-Type":"text/event-stream"}}),()=>{});
  });
});
afterEach(()=>{
  cleanup();
  localStorage.clear();
  sessionStorage.clear();
  saved.length=requests.length=0;
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});
function send(text:string,enter=false) {
  const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input,{target:{value:text}});
  if (enter) fireEvent.keyDown(input,{key:"Enter"});
  else fireEvent.click(screen.getByRole("button",{name:"Send message"}));
  expect(input).toHaveValue("");
  expect(screen.getByText(text)).toBeVisible();
}


const atlas = registerWorkspace("user:gm","world","atlas");
function fourth(binding=atlas, admitted=true, route:"combat"|"players"|"graph"|"index"="combat") {
  return <StrictMode><WorldWorkspaceLayout route={route} pageAdmitted={admitted}
    workspace={binding} Conversation={RegisteredWorldConversation}>
    <div>Atlas fixture</div>
  </WorldWorkspaceLayout></StrictMode>;
}

function adventureSuggestion(state?:"applied"|"discarded"){
  const documentId="aca8422b-644b-439a-b2b8-56e263a6f11d";
  const proposal=authoredFixture(scope.world,documentId,thread,3);
  const message={turn_id:proposal.origin.turn_id,idempotency_key:proposal.origin.idempotency_key,
    user_text:"Put a visitor in the tavern.",assistant_text:"A possible visitor.",
    revision:3,sequence:1,status:"completed",citation_preview:null,authored_references:null,reply_object:null,
    provenance:{world_id:scope.world,surface_id:"plan",surface_resolution:"resolved",surface_instance_id:"original",
      primary_work:{kind:"plan",resolution:"resolved",object_id:documentId,object_revision:7,
        content_sha256:proposal.origin.basis.content_sha256,work_revision_id:proposal.origin.basis.work_revision_id,revision_n:4}}};
  saved.push({...message,...state ? {plan_review_state:state} : {plan_suggestion_id:proposal.origin.action_id}});
  const exact=vi.mocked(getWorldAgentConversationHistory);
  const page={schema:"dmb_agent_conversation_history_v3",conversation_state:"active",world_id:scope.world,
    active_conversation_id:thread,conversation_id:thread,pointer_revision:3,next_before_sequence:null,
    turns:[{...message,lifecycle_status:"completed",plan_proposal:proposal}]};
  exact.mockResolvedValue(page as unknown as Awaited<ReturnType<typeof getWorldAgentConversationHistory>>);
  const bridge={canCaptureAuthoring:vi.fn(()=>true),captureAuthoring:vi.fn(),saveAuthoring:vi.fn()};
  const current=(id=documentId)=><StrictMode>
    <WorldWorkspaceLayout route="plan" pageAdmitted Conversation={RegisteredWorldConversation}>
      <WorldPlanConversationRegistration worldId={scope.world} worldName="Test World"
        documentId={id} revision={7} surfaceInstanceId={"plan-"+id} editBridge={bridge}
        draftGeneration={1} selectionGeneration={0} savedDirty={false} pageReady saveInFlight={false}/>
    </WorldWorkspaceLayout>
  </StrictMode>;
  return {current,bridge,exact,page,proposal};
}

it.each(["delivered","lost","history","wrong action","wrong revision","stale"])(
  "opens only the verified World suggestion on its original Adventure after %s",async mode=>{
    vi.stubGlobal("crypto",webcrypto);
    const {current,bridge,exact,proposal}=adventureSuggestion();
    const origin=proposal.origin;
    const ref={plan_suggestion_id:origin.action_id,plan_suggestion_basis:{...origin.basis}};
    const live=mode==="delivered" || mode==="lost";
    if(live) {
      saved.length=0;
      nextSuggestion=proposal;
      loseTerminal=mode==="lost";
    } else {
      Object.assign(saved[0],ref,{provenance:{world_id:"world",surface_id:"plan",surface_resolution:"resolved",
        surface_instance_id:"original",primary_work:{kind:null,resolution:"absent"}}});
    }
    const ordinary=history.getMockImplementation()!;
    const reads:string[]=[];
    history.mockImplementation(async(url,init,...rest)=>{
      if(!String(url).includes("/plan-proposals/")) return ordinary(url,init,...rest);
      reads.push(String(url));
      expect(init?.method??"GET").toBe("GET");
      if(String(url).includes("/suggestion?")) {
        expect(init?.cache).toBe("no-store");
        return respond(proposal,mode==="stale"?409:200);
      }
      return respond({schema:"dmb_plan_authoring_review_snapshot_v1",world_id:"world",action_id:origin.action_id,
        origin_sha256:"b".repeat(64),review:{schema:"dmb_plan_authoring_review_v1",world_id:"world",action_id:origin.action_id,
          revision:2,state:"discarded",markdown:"Retained.",origin_sha256:"b".repeat(64),capture:proposal.capture,applications:[]}});
    });
    const view=render(current());
    if(live) {
      await screen.findByRole("textbox");
      send("Put a visitor in the tavern.");
    }
    const review={name:"Review Adventure suggestion"};
    await screen.findByRole("button",review);
    view.rerender(current(choiceKey));
    expect(screen.queryByRole("button",review)).toBeNull();
    view.rerender(current());
    expect(reads).toEqual([]);
    if(mode==="wrong action") origin.action_id=choiceKey;
    if(mode==="wrong revision") origin.basis.revision_n++;
    fireEvent.click(await screen.findByRole("button",review));
    if(live || mode==="history") {
      await screen.findByText("Suggestion discarded.");
      // StrictMode remounts the existing review's read effect. Only the click reads the private proposal.
      expect(reads.length).toBeGreaterThan(1);
      expect(reads.slice(1).every(path=>path.endsWith("/review"))).toBe(true);
    } else {
      await screen.findByText(/couldn’t verify this saved suggestion/);
      expect(reads).toHaveLength(1);
    }
    expect(reads[0]).toBe(`/api/live/agent/worlds/world/plan-proposals/${ref.plan_suggestion_id}/suggestion?conversation_id=${thread}&turn_id=${origin.turn_id}&revision=3&pointer_revision=3`);
    expect(exact).not.toHaveBeenCalled();
    expect(bridge.saveAuthoring).not.toHaveBeenCalled();
    send("Does the visitor know us?",true);
    await screen.findByText(live?"Reply 2":"Reply 1");
  });

it.each(["applied","discarded"] as const)("shows only the final %s Adventure outcome across pages without reopening the suggestion",async state=>{
  const {current,bridge,exact}=adventureSuggestion(state);
  const view=render(fourth());
  const label=state==="applied" ? "Suggestion saved in the Adventure." : "Suggestion discarded.";
  await screen.findByText(label);
  view.rerender(current());
  expect(screen.getByText(label)).toBeVisible();
  expect(screen.getByText("A possible visitor.")).not.toBeVisible();
  fireEvent.click(screen.getByText("Original suggestion"));
  expect(screen.getByText("A possible visitor.")).toBeVisible();
  expect(screen.queryByRole("button",{name:"Review Adventure suggestion"})).toBeNull();
  expect(exact).not.toHaveBeenCalled();
  expect(bridge.canCaptureAuthoring).not.toHaveBeenCalled();
});

it.each(["unavailable","identity","pointer","revision","work","number","content","digest","retired","applying","applied","valid"])("isolates %s Adventure suggestion review from conversation",async mode=>{
  vi.stubGlobal("crypto",webcrypto);
  const {current,bridge,exact,page,proposal}=adventureSuggestion();
  const view=render(current(choiceKey));
  await screen.findByText("A possible visitor.");
  expect(screen.queryByRole("button",{name:"Review Adventure suggestion"})).toBeNull();
  view.rerender(current());
  const button=await screen.findByRole("button",{name:"Review Adventure suggestion"});
  expect(exact).not.toHaveBeenCalled();
  expect(bridge.canCaptureAuthoring).not.toHaveBeenCalled();
  if(mode==="unavailable" || mode==="applying") bridge.canCaptureAuthoring.mockReturnValue(false);
  if(mode==="identity") proposal.origin.action_id=crypto.randomUUID();
  if(mode==="pointer") page.pointer_revision++;
  if(mode==="revision") proposal.origin.expected_turn_revision++;
  if(mode==="work") proposal.origin.basis.work_revision_id=crypto.randomUUID();
  if(mode==="number") proposal.origin.basis.revision_n++;
  if(mode==="content") page.turns[0].provenance.primary_work.content_sha256="a".repeat(64);
  if(mode==="digest") proposal.replacement_markdown="Changed.";
  let finish!:()=>void;
  if(mode==="retired") exact.mockImplementation(()=>new Promise(resolve=>{finish=()=>resolve(page as never);}));
  const ordinary=history.getMockImplementation()!;
  const reviewReads:string[]=[];
  history.mockImplementation(async(url,init,...rest)=>{
    if(!String(url).includes("/plan-proposals/")) return ordinary(url,init,...rest);
    reviewReads.push(init?.method??"GET");
    return respond({schema:"dmb_plan_authoring_review_snapshot_v1",world_id:"world",action_id:proposal.origin.action_id,
      origin_sha256:"b".repeat(64),review:{schema:"dmb_plan_authoring_review_v1",world_id:"world",
        action_id:proposal.origin.action_id,revision:2,
        state:mode==="unavailable"?"editing":mode==="applying"?"applying":mode==="applied"?"applied":"discarded",
        markdown:"Retained.",origin_sha256:"b".repeat(64),
        capture:proposal.capture,applications:[]}});
  });
  fireEvent.click(button);
  if(mode==="retired"){
    view.rerender(shell("build"));
    await act(async()=>finish());
    expect(exact.mock.calls[0][1]?.signal?.aborted).toBe(true);
  }else if(mode==="valid" || mode==="applied" || mode==="applying" || mode==="unavailable"){
    if(mode==="applying") await screen.findByRole("button",{name:"Finish pending Save"});
    else if(mode==="unavailable") await screen.findByText(/editor is unavailable/);
    else {
      const label=mode==="applied" ? "Suggestion saved in the Adventure." : "Suggestion discarded.";
      expect((await screen.findByText(label)).hasAttribute("data-conversation-reply")).toBe(true);
      view.rerender(shell("build"));
      expect(screen.getByText(label)).toBeVisible();
      view.rerender(current());
      expect(screen.getByText(label)).toBeVisible();
      expect(screen.queryByRole("button",{name:"Review Adventure suggestion"})).toBeNull();
      expect(exact).toHaveBeenCalledOnce();
    }
    expect(exact).toHaveBeenCalledWith("world",expect.objectContaining({limit:1,beforeSequence:2,includeTurnCorrelation:true}));
    expect(reviewReads.length).toBeGreaterThan(0);
    expect(reviewReads.every(method=>method==="GET")).toBe(true);
  }else await screen.findByText(/couldn’t verify this saved suggestion/);
  if(!["valid","applied","applying","unavailable"].includes(mode)) expect(reviewReads).toEqual([]);
  expect(bridge.captureAuthoring).not.toHaveBeenCalled();
  expect(bridge.saveAuthoring).not.toHaveBeenCalled();
  send("Could the visitor be a spy?",true);
  await screen.findByText("Reply 1");
  expect(requests).toHaveLength(1);
});

const placements = ["build","plan","play","empty","fourth"] as const;
function placed(place:typeof placements[number]) {
  return place==="fourth" ? fourth() : place==="empty" ? shell("play",false) : shell(place,true,false);
}

it.each(placements)("keeps the saved conversation draft bound to its turn through %s and back",async place=>{
  const start=render(shell("build"));
  send("Draft the Meat Mind variant.");
  await screen.findByText("Reply saved.");
  start.unmount();
  const turn=saved[0].turn_id;
  Object.assign(saved[0],{conversation_draft_available:true,variant_draft_reviewed:true});
  const url="/api/live/agent/worlds/world/conversations/"+thread+"/drafts/"+turn;
  const normal=history.getMockImplementation()!;
  const reads:RequestInit[]=[];
  history.mockImplementation(async (path,init,...rest)=>{
    if (String(path)!==url) return normal(path,init,...rest);
    reads.push(init!);
    return respond(init?.method==="PUT" ? {revision:3,markdown:"It wants freedom."}
      : {revision:2,markdown:"Trapped under the city.",variant_review_ids:[choiceKey]});
  });
  const peer=peerChannel();
  const view=render(placed(place));
  const open=await screen.findByRole("button",{name:"Open draft"});
  expect(open.closest("[data-conversation-reply]")).toBeNull();
  expect(reads).toHaveLength(0);
  fireEvent.click(open);
  const draft=await screen.findByRole("textbox",{name:"Draft Markdown"});
  expect(await screen.findByRole("button",{name:"Review statblock variant"})).toBeVisible();
  fireEvent.change(draft,{target:{value:"It wants freedom."}});
  view.rerender(shell("plan"));
  history.mockClear();
  await peer.hint();
  expect(history).not.toHaveBeenCalled();
  expect(screen.getByRole("textbox",{name:"Draft Markdown"})).toHaveValue("It wants freedom.");
  expect(screen.queryByRole("button",{name:"Review statblock variant"})).toBeNull();
  send("Could the party negotiate?",true);
  await screen.findByText("Reply 2");
  expect(reads).toHaveLength(1);
  expect(requests[1].conversation_baseline.observed_reply_id).toBe(turn);
  expect(JSON.stringify(requests[1])).not.toContain("It wants freedom.");
  fireEvent.click(screen.getByRole("button",{name:"Save draft"}));
  await waitFor(()=>expect(screen.getByRole("button",{name:"Save draft"})).toBeDisabled());
  expect(reads).toHaveLength(2);
  await waitFor(()=>expect(history.mock.calls.some(([path])=>String(path).includes("/active/messages"))).toBe(true));
  expect(reads[1].method).toBe("PUT");
  expect(JSON.parse(String(reads[1].body))).toEqual({expected_revision:2,markdown:"It wants freedom."});
  expect(requests).toHaveLength(2);
});

it.each(["foreign","malformed"])("keeps the saved reply and the next Send after %s selections",async kind=>{
  const view=render(shell("build"));
  send("Describe the watchtower.");
  await screen.findByText("Reply 1");
  view.unmount();
  saved[0].authored_references={schema:"dmb_authored_references_v2",references:[
    {schema:"dmb_authored_graph_reference_v1",managed_world_id:kind==="foreign"?"other":"world",
      native_world_id:"native",binding_version:1,graph_revision:"revision",node_id:"gate",label:"Hidden gate",
      ...(kind==="malformed"?{authority:true}:{})},
  ]};
  render(shell("plan"));
  await screen.findByText("Reply 1");
  expect(screen.getByText("Describe the watchtower.")).toBeVisible();
  expect(screen.queryByRole("region",{name:"Message references"})).toBeNull();
  expect(screen.queryByText(/Hidden gate/)).toBeNull();
  expect(inspectNativeGraph).not.toHaveBeenCalled();
  send("How high is it?",true);
  await screen.findByText("Reply 2");
  expect(JSON.stringify(requests[1])).not.toContain("Hidden gate");
});

const selectionScope={managed_world_id:"world",native_world_id:"native",binding_version:1};
async function chooseGate(){
  vi.mocked(getNativeGraphObjects).mockResolvedValue({schema:"dmb_native_graph_objects_v1",
    scope:{...selectionScope,revision_id:"r1",scope_mode:"world",campaign_id:null},
    identity:{space_id:"native",revision_id:"r1"},completeness:{status:"complete",reason:null},
    connections:0,objects:[{id:"gate",names:["Gate"]}]});
  fireEvent.click(screen.getByRole("button",{name:"@ Reference"}));
  const search=await screen.findByRole("searchbox",{name:"Find an object"});
  expect(search.closest("form")).toBeNull();
  fireEvent.click(await screen.findByRole("button",{name:"Add Gate"}));
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toHaveFocus();
  expect(getNativeSourceCatalog).not.toHaveBeenCalled();
  expect(inspectNativeGraph).not.toHaveBeenCalled();
}

it.each(placements)("attaches only on the original %s message through reload and navigation",async place=>{
  const view=render(placed(place));
  expect(getNativeSourceCatalog).not.toHaveBeenCalled();
  expect(getNativeGraphObjects).not.toHaveBeenCalled();
  await chooseGate();
  expect(requests).toHaveLength(0);
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input(),{target:{value:"Who was here?"}});
  view.rerender(fourth(atlas,true,"players"));
  expect(input()).toHaveValue("");
  expect(screen.queryByRole("button",{name:"Remove reference Gate"})).toBeNull();
  view.unmount();
  const reload=render(placed(place));
  expect(input()).toHaveValue("Who was here?");
  await screen.findByRole("button",{name:"Remove reference Gate"});
  expect(getNativeSourceCatalog).not.toHaveBeenCalled();
  vi.mocked(getNativeGraphObjects).mockClear();
  loseTerminal=true;
  if (place==="plan" || place==="empty") fireEvent.keyDown(input(),{key:"Enter"});
  else fireEvent.click(screen.getByRole("button",{name:"Send message"}));
  expect(screen.queryByRole("button",{name:"Remove reference Gate"})).toBeNull();
  reload.rerender(fourth(atlas,true,"players"));
  await screen.findByText("Reply saved.");
  expect(await screen.findByRole("region",{name:"Message references"})).toHaveTextContent("@Gate");
  expect(requests).toHaveLength(1);
  expect(requests[0].authored_references).toEqual({schema:"dmb_authored_references_v2",references:[
    {...selectionScope,schema:"dmb_authored_graph_reference_v1",graph_revision:"r1",node_id:"gate",label:"Gate"}]});
  send("What happens next?");
  await screen.findByText("Reply 2");
  expect(requests[1]).not.toHaveProperty("authored_references");
  expect(getNativeGraphObjects).not.toHaveBeenCalled();
  expect(getNativeSourceCatalog).not.toHaveBeenCalled();
});

it("keeps a selection-only draft on the Adventure through active play and reload",async()=>{
  function ActiveSession(){
    usePublishWorldPlayConversation({worldId:scope.world,runId:"run",parentPlanId:thread,
      runRevision:2,beatId:"beat",sceneId:"scene",surfaceInstanceId:"active"});
    return null;
  }
  const view=render(<WorldWorkspaceLayout route="plan" pageAdmitted Conversation={RegisteredWorldConversation}>
    <WorldPlanConversationRegistration worldId={scope.world} worldName="Test World"
      documentId={thread} revision={2} surfaceInstanceId="plan-1" editBridge={null}
      draftGeneration={1} selectionGeneration={0} savedDirty={false} pageReady saveInFlight={false}/>
  </WorldWorkspaceLayout>);
  await chooseGate();
  view.unmount();
  const current=render(<WorldWorkspaceLayout route="play" pageAdmitted Conversation={RegisteredWorldConversation}>
    <ActiveSession/>
  </WorldWorkspaceLayout>);
  await screen.findByRole("button",{name:"Remove reference Gate"});
  expect(screen.getByRole("button",{name:"Send message"})).toBeDisabled();
  current.rerender(shell("play"));
  expect(screen.queryByRole("button",{name:"Remove reference Gate"})).toBeNull();
  send("What next?");
  await screen.findByText("Reply 1");
  expect(requests[0]).not.toHaveProperty("authored_references");
});

function SessionRegistration({id,world,unavailable,parent}:{id:string;world:string;unavailable:boolean;parent:boolean}){
  usePublishWorldPlayConversation({worldId:world,runId:id,parentPlanId:parent?thread:undefined,runRevision:2,
    beatId:"beat",sceneId:"scene",surfaceInstanceId:"session-"+id},unavailable?"unavailable":null);
  return null;
}
function admittedSession(id="run",world="world",unavailable=false,parent=true){
  return <WorldWorkspaceLayout route="play" pageAdmitted Conversation={RegisteredWorldConversation}>
    <SessionRegistration id={id} world={world} unavailable={unavailable} parent={parent}/>
  </WorldWorkspaceLayout>;
}

it("preserves the active session draft when its parent arrives between typing and Enter",async()=>{
  const view=render(admittedSession());
  const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input,{target:{value:"Keep this Adventure draft"}});
  view.rerender(admittedSession("run","world",false,false));
  expect(input).toHaveValue("");
  await chooseGate();
  fireEvent.change(input,{target:{value:"Send only this session draft"}});
  view.rerender(admittedSession());
  expect(input).toHaveFocus();
  expect(input).toHaveValue("Send only this session draft");
  expect(screen.getByRole("button",{name:"Remove reference Gate"})).toBeVisible();
  fireEvent.keyDown(input,{key:"Enter"});
  await screen.findByText("Reply 1");
  expect(requests).toHaveLength(1);
  expect(requests[0].message).toBe("Send only this session draft");
  expect(requests[0].authored_references?.references).toMatchObject([{node_id:"gate"}]);
  fireEvent.click(screen.getByRole("button",{name:"Return to Adventure draft"}));
  expect(input).toHaveValue("Keep this Adventure draft");
  expect(screen.queryByRole("button",{name:"Remove reference Gate"})).toBeNull();
});

it.each([true,false])("keeps both Adventure and session drafts and sends only the chosen one (text %s)",async hasText=>{
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  const open=()=>screen.getByRole("button",{name:"Open session draft"});
  const session=render(shell("play"));
  await chooseGate();
  if (hasText) fireEvent.change(input(),{target:{value:"Question from play"}});
  session.unmount();
  const first=render(admittedSession());
  expect(input()).toHaveValue("");
  fireEvent.change(input(),{target:{value:"Question about the Adventure"}});
  fireEvent.click(open());
  expect(input()).toHaveFocus();
  expect(input()).toHaveValue(hasText?"Question from play":"");
  await screen.findByRole("button",{name:"Remove reference Gate"});
  fireEvent.click(screen.getByRole("button",{name:"Return to Adventure draft"}));
  expect(input()).toHaveValue("Question about the Adventure");
  expect(screen.queryByRole("button",{name:"Remove reference Gate"})).toBeNull();
  first.unmount();
  const view=render(admittedSession());
  expect(input()).toHaveValue("Question about the Adventure");
  fireEvent.click(open());
  expect(input()).toHaveValue(hasText?"Question from play":"");
  view.rerender(admittedSession("other"));
  expect(input()).toHaveValue("Question about the Adventure");
  expect(screen.queryByRole("button",{name:"Open session draft"})).toBeNull();
  view.rerender(admittedSession());
  expect(input()).toHaveValue("Question about the Adventure");
  fireEvent.click(open());
  expect(requests).toHaveLength(0);
  send("What did they notice?",true);
  await screen.findByText("Reply 1");
  expect(requests[0].surface.surface_id).toBe("play");
  expect(requests[0].authored_references?.references).toMatchObject([{node_id:"gate"}]);
  fireEvent.click(screen.getByRole("button",{name:"Return to Adventure draft"}));
  expect(input()).toHaveValue("Question about the Adventure");
  expect(screen.queryByRole("button",{name:"Open session draft"})).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Send message"}));
  await screen.findByText("Reply 2");
  expect(requests[1].message).toBe("Question about the Adventure");
  expect(requests[1]).not.toHaveProperty("authored_references");
});

it.each(["unavailable","foreign"])("keeps Send independent of a %s session registration",async mode=>{
  const view=render(admittedSession());
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input(),{target:{value:"Private Adventure draft"}});
  view.rerender(shell("play"));
  await chooseGate();
  view.rerender(admittedSession("run",mode==="foreign"?"elsewhere":"world",mode==="unavailable"));
  expect(input()).toHaveValue("");
  expect(screen.queryByRole("button",{name:"Open session draft"})).toBeNull();
  expect(screen.queryByRole("button",{name:"Remove reference Gate"})).toBeNull();
  send("Imagine an island.");
  await screen.findByText("Reply 1");
  expect(requests[0]).not.toHaveProperty("authored_references");
  expect(requests[0]).not.toHaveProperty("origin_work");
  view.rerender(admittedSession());
  expect(input()).toHaveValue("Private Adventure draft");
  expect(screen.getByRole("button",{name:"Open session draft"})).toBeEnabled();
});

it("keeps typing and Send available through object and source outages",async()=>{
  vi.mocked(getNativeGraphObjects).mockRejectedValue(new Error("internal graph diagnostic"));
  vi.mocked(getNativeSourceCatalog).mockRejectedValue(new Error("internal source diagnostic"));
  render(fourth());
  fireEvent.click(screen.getByRole("button",{name:"@ Reference"}));
  await screen.findByText("World objects are unavailable right now.");
  expect(getNativeSourceCatalog).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Sources"}));
  await screen.findByText("This source is unavailable right now.");
  expect(screen.queryByText(/internal .* diagnostic/)).toBeNull();
  send("Imagine a visitor.",true);
  await screen.findByText("Reply 1");
  expect(requests[0]).not.toHaveProperty("authored_references");
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toHaveFocus();
});

it("shows the original message selections across workspaces without reading or forwarding them",async()=>{
  const view=render(shell("plan"));
  send("Which route is safer?");
  await screen.findByText("Reply 1");
  view.unmount();
  const scope={managed_world_id:"world",native_world_id:"native",binding_version:1};
  saved[0].authored_references={schema:"dmb_authored_references_v2",references:[
    {...scope,schema:"dmb_authored_graph_reference_v1",graph_revision:"revision",node_id:"gate",label:"Gate"},
    {...scope,schema:"dmb_authored_source_reference_v1",knowledge_revision:"k",source_artifact_id:"book",
      source_revision_id:"v1",evidence_ref_id:"ref",content_sha256:"b".repeat(64),selection_kind:"section",
      section_id:"a".repeat(64),label:"Map notes"},
  ]};
  const loaded=render(shell("play"));
  const references=await screen.findByRole("region",{name:"Message references"});
  expect(references.previousElementSibling).toHaveTextContent("Which route is safer?");
  expect(references).toHaveTextContent("@Map notes");
  expect(references.closest("[data-conversation-reply]")).toBeNull();
  expect(references.querySelector('[aria-label^="Remove reference"],[aria-label="@ Reference"]')).toBeNull();
  expect(screen.getByRole("button",{name:"@ Reference"})).toBeVisible();
  loaded.rerender(fourth());
  await screen.findByRole("button",{name:"Inspect Gate"});
  expect(inspectNativeGraph).not.toHaveBeenCalled();
  send("Give me a twist.",true);
  await screen.findByText("Reply 2");
  expect(JSON.stringify(requests[1])).not.toContain("Map notes");
  expect(requests[1]).not.toHaveProperty("authored_references");
  expect(screen.getAllByRole("region",{name:"Message references"})).toHaveLength(1);
});

it.each([false,true])("keeps an unplaced suggestion notice outside prose across reload (lost terminal %s)",async lost=>{
  const view=render(shell("build"));
  effect="unplaced";
  loseTerminal=lost;
  send("Preview this at the cursor.",true);
  const check=async()=>{
    await screen.findByText("Reply 1");
    const notice=await screen.findByText(/^Chat only[.]/);
    expect(notice).toBeVisible();
    expect(notice.closest("[data-conversation-reply]")).toBeNull();
    expect(screen.queryByText("Review Build suggestion")).toBeNull();
  };
  await check();
  view.unmount();
  render(shell("play"));
  await check();
});

it.each(["delivered","lost","unavailable"] as const)("offers only a confirmed browser preview (%s)",async mode=>{
  const view=render(shell("build"));
  effect=mode==="unavailable"?"bad-accent":"accent";
  loseTerminal=mode==="lost";
  send("Set Buddy’s accent to Sky blue.",true);
  const preview=()=>screen.queryByRole("button",{name:"Preview accent"});
  await screen.findByText("Reply 1");
  if(mode!=="unavailable") {
    await waitFor(()=>expect(preview()).toBeVisible());
    const panel=preview()!.nextElementSibling as HTMLDialogElement;
    panel.showModal=()=>{panel.open=true;};
    panel.close=()=>{panel.open=false;fireEvent(panel,new Event("close"));};
    expect(document.documentElement.dataset.buddyAccent).toBeUndefined();
    fireEvent.click(preview()!);
    expect(document.documentElement.dataset.buddyAccent).toBe("sky");
    view.rerender(shell("plan"));
    expect(document.documentElement.dataset.buddyAccent).toBeUndefined();
  }
  expect(localStorage.getItem("buddy.appearance.settings")).toBeNull();
  view.unmount();
  render(shell("play"));
  await screen.findByText("Reply 1");
  expect(Boolean(preview())).toBe(mode!=="unavailable");
  effect=undefined;
  send("Is the sky blue here?");
  await screen.findByText("Reply 2");
  expect(requests).toHaveLength(2);
  expect(screen.queryAllByRole("button",{name:"Preview accent"})).toHaveLength(mode==="unavailable"?0:1);
  expect(drafts).toHaveLength(0);
});

it.each([false,true])("keeps alternatives independent across navigation, stale saves and reload (lost terminal %s)",async lost=>{
  const peer=peerChannel();
  const view=render(shell("plan"));
  effect="drafts";
  loseTerminal=lost;
  send("Give me two versions to edit in chat.",true);
  const open=(number:number)=>screen.findByRole("button",{name:"Open draft "+number});
  const editor=(number:number)=>screen.findByRole("textbox",{name:"Draft "+number+" Markdown"});
  const save=(number:number)=>screen.getByRole("button",{name:"Save draft "+number});
  const first=await open(1);
  expect(first.closest("[data-conversation-reply]")).toBeNull();
  const url="/api/live/agent/worlds/world/conversations/"+thread+"/drafts/"+saved[0].turn_id+"?draft_number=";
  expect(history.mock.calls.some(([path])=>String(path).includes("/drafts/"))).toBe(false);
  const normal=history.getMockImplementation()!;
  const bodies=["","The singing gate.","The rusted latch."];
  const writes:unknown[]=[];
  let returning=false;
  history.mockImplementation(async (path,init,...rest)=>{
    if (returning && String(path).includes("/active/messages")) {
      return respond({schema:"dmb_active_conversation_messages_v5",world_id:"world",conversation_state:"active",
        active_conversation_id:thread,conversation_id:thread,pointer_revision:5,messages:saved,next_before_sequence:null});
    }
    if (!String(path).includes("/drafts/")) return normal(path,init,...rest);
    const n=path===url+"1"?1:path===url+"2"?2:0;
    if(!n) return respond({},404);
    if(init?.method==="PUT") {
      const data=JSON.parse(String(init.body));
      writes.push([n,data]);
      if(n===1) return respond({detail:"internal stale marker"},409);
      bodies[n]=data.markdown;
    }
    return respond({revision:returning&&n===1?4:n===2 && writes.length?3:n,markdown:bodies[n],variant_review_ids:[choiceKey]});
  });
  fireEvent.click(first);
  fireEvent.click(await open(2));
  expect(await editor(1)).toHaveValue(bodies[1]);
  expect(await editor(2)).toHaveValue(bodies[2]);
  expect(screen.queryByText("Review statblock variant")).toBeNull();
  fireEvent.change(await editor(1),{target:{value:"A private bell."}});
  fireEvent.change(await editor(2),{target:{value:"A listening arch."}});
  view.rerender(shell("build"));
  fireEvent.click(save(2));
  await screen.findByText("Draft 2 saved in chat.");
  fireEvent.click(save(1));
  await screen.findByText("Draft 1 changed elsewhere. Your edits are still here.");
  expect(screen.queryByText("internal stale marker")).toBeNull();
  expect(writes).toEqual([[2,{expected_revision:2,markdown:"A listening arch."}],[1,{expected_revision:1,markdown:"A private bell."}]]);
  effect=undefined;
  send("How would they get inside?");
  await screen.findByText("Reply 2");
  expect(JSON.stringify(requests[1])).not.toContain("A private bell.");
  expect(await editor(1)).toHaveValue("A private bell.");
  expect(save(2)).toBeDisabled();
  const original=saved.slice();
  fireEvent.click(screen.getByRole("button",{name:"New conversation"}));
  await waitFor(()=>expect(screen.queryByText("Reply 1")).toBeNull());
  await waitFor(()=>expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled());
  expect(screen.queryByDisplayValue("A private bell.")).toBeNull();
  saved.push(...original);
  returning=true;
  await peer.hint();
  const held=await screen.findByRole("button",{name:"Open draft 1 (unsaved edits)"});
  history.mockImplementationOnce(async()=>respond({},403));
  fireEvent.click(held);
  await screen.findByText("Couldn’t open draft 1. Try again.");
  expect(screen.queryByDisplayValue("A private bell.")).toBeNull();
  fireEvent.click(held);
  expect(await editor(1)).toHaveValue("A private bell.");
  expect(screen.getByText("Draft 1 changed elsewhere. Your edits are still here.")).toBeVisible();
  fireEvent.click(save(1));
  await waitFor(()=>expect(writes).toHaveLength(3));
  expect(writes[2]).toEqual([1,{expected_revision:1,markdown:"A private bell."}]);
  view.unmount();
  render(shell("play"));
  fireEvent.click(await open(2));
  expect(await editor(2)).toHaveValue("A listening arch.");
  fireEvent.click(await open(1));
  expect(await editor(1)).toHaveValue("The singing gate.");
  expect(screen.getAllByText("Reply 1")).toHaveLength(1);
  expect(requests).toHaveLength(2);
});

it("keeps the composer available when the reviewed variant is ambiguous",async()=>{
  const start=render(shell("build"));
  send("Save the reviewed variant.");
  await screen.findByText("Reply saved.");
  start.unmount();
  saved[0].variant_approval_requested=true;
  const view=render(fourth());
  const find=await screen.findByRole("button",{name:"Find reviewed statblock"});
  history.mockImplementationOnce(async()=>respond({status:"ambiguous"}));
  fireEvent.click(find);
  await screen.findByText(/More than one reviewed variant/);
  expect(history.mock.calls.at(-1)?.[0]).toBe("/api/live/agent/worlds/world/conversations/"+thread+"/turns/"+saved[0].turn_id+"/variant-approval");
  view.rerender(shell("play"));
  send("What might it want?");
  await screen.findByText("Reply 2");
});

it.each([false,true])("shows the selected sheet before history refresh (lost terminal %s)",async lost=>{
  effect="sheet";
  loseTerminal=lost;
  const view=render(placed("fourth"));
  send("How strong is the Ironhide Brute?");
  await screen.findByText("Reply saved.");
  const link=await screen.findByRole("link",{name:"Open Ironhide Brute statblock"});
  expect(link).toHaveAttribute("href","/statblock?world=world&draft="+choiceKey+"&revision=rev_317");
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(lost?1:0);
  view.rerender(shell("plan"));
  expect(screen.getAllByRole("link",{name:"Open Ironhide Brute statblock"})).toHaveLength(1);
});

it("keeps the verified answer without a foreign sheet link",async()=>{
  effect="foreign-sheet";
  render(shell("play"));
  send("What is it?");
  await screen.findByText("Reply saved.");
  expect(screen.getByText("Reply 1")).toBeVisible();
  expect(screen.queryByRole("link",{name:"Open Ironhide Brute statblock"})).toBeNull();
});

it.each(placements)("reopens only the saved statblock revision and requested passage from %s",async place=>{
  const view=render(shell("build"));
  send("What can the Meat Mind do?");
  await screen.findByText("Reply saved.");
  view.unmount();
  const graph={managed_world_id:"world",native_world_id:"native",scope_mode:"world" as const,
    campaign_id:null,binding_version:1,revision_id:"rev:reviewed"};
  const source={assertion_id:"assertion:reviewed",evidence_ref_id:"ev:"+"a".repeat(64)};
  const reference={world_id:"world",name:"Meat Mind",draft_id:choiceKey,revision_id:"rev_2718",
    pdf_sources:{scope:graph,support:[source]}};
  saved[0].saved_statblocks=[reference];
  const read=vi.mocked(inspectNativeGraph);
  read.mockResolvedValueOnce({schema:"dmb_native_graph_source_v1",scope:graph,source:{
    evidence_ref_id:source.evidence_ref_id,status:"available",text:"It hears through walls.",
    source_artifact_id:"src:draft",source_revision_id:"srev:draft",body_sha256:"a".repeat(64),
    span_sha256:"a".repeat(64),span_start_byte:0,span_end_byte:23,source_authority_epoch:1,
  }});
  const host=render(placed(place));
  const link=await screen.findByRole("link",{name:"Open Meat Mind statblock"});
  expect(link.closest("[data-conversation-reply]")).toBeNull();
  expect(link).toHaveAttribute("href","/statblock?world=world&draft="+choiceKey+"&revision=rev_2718");
  fireEvent.click(await screen.findByText("Reviewed statblock sources"));
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Open stored passage 1"}));
  await screen.findByText("It hears through walls.");
  expect(read).toHaveBeenCalledOnce();
  expect(read).toHaveBeenCalledWith(graph,{kind:"source",...source});
  host.rerender(shell("plan"));
  send("Give me a surprise.",true);
  await screen.findByText("Reply 2");
  expect(requests).toHaveLength(2);
  expect(requests[1].conversation_baseline.observed_reply_id).toBe(saved[0].turn_id);
  expect(read).toHaveBeenCalledOnce();
});

it("shows local Send timing in the saved reply Inspector",async ()=>{
  render(shell("plan"));
  send("Time this reply");
  await screen.findByText("Reply saved.");
  const turn=String(saved[0].turn_id);
  vi.mocked(getWorldAgentTurnContextTrace).mockResolvedValueOnce({
    schema:"dmb_agent_turn_context_trace_response_v1",world_id:"world",turn_id:turn,attempts:[]});
  fireEvent.click(screen.getByText("Trace"));
  fireEvent.click(await screen.findByText("Browser reply timing"));
  expect(screen.getByText("Saved reply confirmed").nextElementSibling).toHaveTextContent(/ms/);
  fireEvent.click(screen.getByRole("tab",{name:"Evidence"}));
  expect(screen.queryByText("Browser reply timing")).not.toBeVisible();
});

it.each(placements)("opens the shared trace only for the saved turn after navigation and reload from %s",async place=>{
  const view=render(placed(place));
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  send("Where did the water go?");
  await screen.findByText("Reply 1");
  expect(screen.queryByText("Trace")).toBeNull();
  release();
  await screen.findByText("Reply saved.");
  const summary=screen.getByText("Trace");
  expect(summary.closest("[data-conversation-reply]")).toBeNull();
  expect(summary.closest("details")).not.toHaveAttribute("open");
  view.unmount();
  render(shell("plan"));
  const trigger=await screen.findByText("Trace");
  const read=vi.mocked(getWorldAgentTurnContextTrace);
  expect(read).not.toHaveBeenCalled();
  const turn=String(saved[0].turn_id);
  read.mockResolvedValueOnce({schema:"dmb_agent_turn_context_trace_response_v1",world_id:"world",turn_id:turn,attempts:[]});
  fireEvent.click(trigger);
  fireEvent.click(await screen.findByRole("tab",{name:"Evidence"}));
  await screen.findByText("No retrieval trail was captured for this reply.");
  expect(read).toHaveBeenCalledTimes(1);
  expect(read).toHaveBeenCalledWith("world",turn,expect.any(AbortSignal));
  const evidence=screen.getByRole("tab",{name:"Evidence"});
  fireEvent.keyDown(evidence,{key:"ArrowRight"});
  expect(screen.getByRole("tab",{name:"Inspector"})).toHaveFocus();
  expect(screen.queryByText("Browser reply timing")).toBeNull();
  expect(read).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button",{name:"Close trace"}));
  await waitFor(()=>expect(trigger.closest("details")).not.toHaveAttribute("open"));
  expect(requests).toHaveLength(1);
});

it("shares the evidence read with the trace toolbar across tabs", async () => {
  const binding={worldId:"world",conversationId:thread,turnId:crypto.randomUUID()};
  const read=vi.mocked(getWorldAgentTurnContextTrace);
  read.mockResolvedValueOnce({schema:"dmb_agent_turn_context_trace_response_v1",world_id:"world",
    turn_id:binding.turnId,attempts:[{schema:"dmb_turn_context_trace_v1",trace_id:"attempt",
      world_id:"world",conversation_id:thread,turn_id:binding.turnId,attempt:1,execution_start_sequence:0,
      started_at:"2026-10-13T00:00:00Z",closed_at:"2026-10-13T00:00:01Z",
      terminal_status:"completed",capture_status:"complete",capture_failure_code:null,observations:[]}]});
  render(<WorldReplyTrace {...binding} lifecycle="completed"/>);
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Trace"));
  expect(await screen.findByTitle("Private trace")).toBeVisible();
  expect(screen.queryByRole("button",{name:"Explore trace"})).toBeNull();
  expect(screen.getAllByRole("tab")).toHaveLength(2);
  for (const name of ["Evidence","Inspector"]) {
    fireEvent.click(screen.getByRole("tab",{name}));
    expect(screen.getByRole("button",{name:"Copy trace"})).toBeVisible();
  }
  expect(read).toHaveBeenCalledTimes(1);
});

it.each([false,true])("resolves the shared trace default on first open and retains the reader's choice (opened while running %s)",async early=>{
  const binding={worldId:"world",conversationId:thread,turnId:crypto.randomUUID()};
  const read=vi.mocked(getWorldAgentTurnContextTrace);
  read.mockResolvedValue({schema:"dmb_agent_turn_context_trace_response_v1",world_id:"world",turn_id:binding.turnId,attempts:[]});
  const view=render(<WorldReplyTrace {...binding} lifecycle="running"/>);
  const trigger=screen.getByText("Trace");
  if(early){
    fireEvent.click(trigger);
    await screen.findByRole("tab",{name:"Inspector",selected:true});
    fireEvent.click(screen.getByRole("tab",{name:"Evidence"}));
  }
  view.rerender(<WorldReplyTrace {...binding} lifecycle="completed"/>);
  if(!early) fireEvent.click(trigger);
  expect(await screen.findByRole("tab",{name:early?"Evidence":"Inspector",selected:true})).toBeVisible();
});

it("cancels the shared trace read when the GM closes it",async()=>{
  render(fourth());
  send("What did the scout find?");
  const trigger=await screen.findByText("Trace");
  const read=vi.mocked(getWorldAgentTurnContextTrace);
  read.mockImplementationOnce(()=>new Promise(()=>{}));
  fireEvent.click(trigger);
  await waitFor(()=>expect(read).toHaveBeenCalledTimes(1));
  const signal=read.mock.calls[0][2]!;
  expect(signal.aborted).toBe(false);
  fireEvent.click(trigger);
  await waitFor(()=>expect(signal.aborted).toBe(true));
  expect(screen.getByText("Reply 1")).toBeVisible();
  expect(requests).toHaveLength(1);
});

it("rejects another turn’s shared trace and still accepts the next question",async()=>{
  render(fourth());
  send("How high is the wall?");
  await screen.findByText("Reply saved.");
  vi.mocked(getWorldAgentTurnContextTrace).mockResolvedValueOnce({
    schema:"dmb_agent_turn_context_trace_response_v1",world_id:"world",turn_id:crypto.randomUUID(),attempts:[],
  });
  fireEvent.click(screen.getByText("Trace"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Execution trace is unavailable");
  expect(screen.getByText("Reply 1")).toBeVisible();
  send("Can we climb it?",true);
  await screen.findByText("Reply 2");
  expect(requests.map(r=>r.message)).toEqual(["How high is the wall?","Can we climb it?"]);
  expect(requests[1].conversation_baseline.observed_reply_id).toBe(saved[0].turn_id);
});

for (const place of placements) {
  it.each([true,false])(`answers independent discussion without a workspace notice in ${place} (Enter %s)`,async enter=>{
    const view=render(placed(place));
    send("Imagine a traveler.",enter);
    await screen.findByText("Reply saved.");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getAllByRole("status").map(node=>node.textContent)).toEqual(["Reply saved."]);
    expect(requests).toHaveLength(1);
    expect(requests[0].primary_work).toBeNull();
    expect(textBetween).not.toHaveBeenCalled();
    view.rerender(shell("plan",false));
    send("Where did they come from?",!enter);
    await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
    expect(requests[1].conversation_baseline.observed_reply_id).toBe(saved[0].turn_id);
  });

  it.each([true,false])(`preserves unsent text after access expires in ${place} (Enter %s)`,async enter=>{
    const normal=history.getMockImplementation()!;
    history.mockImplementation(async()=>respond({},401));
    const view=render(placed(place));
    send("The queen is in exile.",enter);
    await act(async()=>{});
    send("Who has the crown?",!enter);
    expect(requests).toHaveLength(0);
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    scope.subject="new-gm";
    history.mockImplementation(normal);
    view.rerender(shell("play"));
    fireEvent.focus(window);
    await act(async()=>{});
    expect(screen.queryByText("The queen is in exile.")).toBeNull();
    expect(screen.queryByText("Who has the crown?")).toBeNull();
    send("A different story.",enter);
    await screen.findByText("Reply saved.");
    expect(requests.map(r=>r.message)).toEqual(["A different story."]);
  });

  it.each([true,false])(`survives unavailable browser storage and locks in ${place} (Enter %s)`,async enter=>{
    const locks=Object.getOwnPropertyDescriptor(navigator,"locks");
    const denied=()=>{throw new Error("Storage is blocked");};
    const inspect=vi.fn(denied);
    Object.defineProperty(navigator,"locks",{get:inspect,configurable:true});
    const storage=vi.spyOn(Storage.prototype,"getItem").mockImplementation(denied);
    let release!:()=>void;
    try {
      barrier=new Promise(resolve=>{release=resolve;});
      const view=render(placed(place));
      send("A silver key.",enter);
      await screen.findByText(/may lose track of the reply/);
      expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toHaveFocus();
      send("Why is it warm?",!enter);
      expect(screen.getAllByRole("listitem")).toHaveLength(2);
      expect(requests).toHaveLength(1);
      await act(async()=>release());
      await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
      expect(requests).toHaveLength(2);
      expect(new Set(requests.map(r=>r.turn_id)).size).toBe(2);
      expect(inspect).not.toHaveBeenCalled();
      expect(textBetween).not.toHaveBeenCalled();
      view.unmount();
      render(placed(place));
      await screen.findByText("Reply 2");
      expect(screen.getAllByRole("listitem")).toHaveLength(2);
      fireEvent.click(screen.getByRole("button",{name:"New conversation"}));
      send("In another town.",enter);
      await screen.findByText("Reply 3");
      expect(screen.queryByText("A silver key.")).toBeNull();
      expect(requests[2].conversation_baseline.expected_active_conversation_id).not.toBe(thread);
      expect(postWorldAgentNewConversation).toHaveBeenCalledOnce();
    } finally {
      release();
      storage.mockRestore();
      if (locks) Object.defineProperty(navigator,"locks",locks);
      else Reflect.deleteProperty(navigator,"locks");
    }
  });

  it.each([true,false])(`isolates a lost reply and damaged records in ${place} (Enter %s)`,async enter=>{
    const record='buddy.discussion.v1:["user:gm","world"]:'+crypto.randomUUID();
    const draft=composerDraftStorageKey(JSON.stringify(["user:gm","world"]));
    localStorage.setItem(record,"{damaged");
    sessionStorage.setItem(draft,"{unreadable");
    const view=render(placed(place));
    loseTerminal=true;
    vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:"unseen"});
    send("Watch the east gate.",enter);
    const check=await screen.findByRole("button",{name:"Check reply"});
    send("Which guard sees it?",!enter);
    await screen.findByText("Reply saved.");
    fireEvent.click(check);
    await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
    expect(screen.getAllByText("Reply 1")).toHaveLength(1);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(2);
    for (const [,key] of vi.mocked(getWorldTurnOutcome).mock.calls) expect(key).toBe(requests[0].turn_id);
    expect(localStorage.getItem(record)).toBe("{damaged");
    expect(sessionStorage.getItem(draft)).toBe("{unreadable");
    view.unmount();
    render(placed(place));
    await screen.findByText("Reply 2");
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(requests).toHaveLength(2);
    expect(textBetween).not.toHaveBeenCalled();
  });

  it.each([true,false])(`resumes after offline admission in ${place} (Enter %s)`,async enter=>{
    const online=vi.spyOn(navigator,"onLine","get").mockReturnValue(false);
    const normal=history.getMockImplementation()!;
    try {
      history.mockRejectedValue(new TypeError("offline"));
      render(placed(place));
      send("The sun is gone.",enter);
      await screen.findByRole("button",{name:"Check conversation"});
      expect(requests).toHaveLength(0);
      send("How do they navigate?",!enter);
      expect(screen.getAllByRole("listitem")).toHaveLength(2);
      expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBeEnabled();
      history.mockImplementation(normal);
      online.mockReturnValue(true);
      fireEvent(window,new Event("online"));
      await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
      expect(requests.map(r=>r.message)).toEqual(["The sun is gone.","How do they navigate?"]);
      expect(textBetween).not.toHaveBeenCalled();
    } finally { online.mockRestore(); }
  });

  it.each([true,false])(`keeps a failed reply separate from the next question in ${place} (Enter %s)`,async enter=>{
    render(placed(place));
    loseTerminal=true;
    vi.mocked(getWorldTurnOutcome).mockImplementationOnce(async (_,key)=>{
      const item=saved[0];
      Object.assign(item,{status:"failed",assistant_text:null});
      return {status:"found",saved_turn:{...item,schema:"dmb_saved_turn_v1",world_id:"world",conversation_id:thread,
        client_turn_id:key,client_thread_id:key,trace_ref:{turn_id:item.turn_id},attachments:[]}};
    });
    send("The sentry is missing.",enter);
    await screen.findByText("Buddy couldn’t finish this reply.");
    expect(screen.queryByText("Reply 1")).toBeNull();
    send("What is on the desk?",!enter);
    await screen.findByText("Reply saved.");
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(requests).toHaveLength(2);
    expect(requests[1].conversation_baseline.observed_reply_id).toBeNull();
    expect(textBetween).not.toHaveBeenCalled();
  });
}

function peerChannel() {
  const post=vi.fn();
  let receive:((event:{data:unknown})=>void)|undefined;
  vi.stubGlobal("BroadcastChannel",class {
    constructor(readonly name:string) {}
    set onmessage(fn:typeof receive) {if (this.name==="buddy-conversation-selection") receive=fn;}
    postMessage(data:unknown) {if (this.name==="buddy-conversation-selection") post(data);}
    close() {if (this.name==="buddy-conversation-selection") receive=undefined;}
  });
  return {post, hint:(data:unknown="refresh")=>act(async()=>{receive!({data});})};
}

it("announces a verified New only once without any World or thread data",async()=>{
  const peer=peerChannel();
  render(fourth());
  const button=screen.getByRole("button",{name:"New conversation"});
  await waitFor(()=>expect(button).toBeEnabled());
  expect(peer.post).not.toHaveBeenCalled();
  fireEvent.click(button);
  await waitFor(()=>expect(peer.post.mock.calls).toEqual([["refresh"]]));
  send("Turn the bridge into a puzzle.");
  await screen.findByText("Reply saved.");
  expect(peer.post).toHaveBeenCalledTimes(1);
});

const peerKey="buddy-conversation-selection";
function storageHint(value:string|null,key=peerKey) {
  return act(async()=>{window.dispatchEvent(new StorageEvent("storage",{key,newValue:value,storageArea:localStorage}));});
}

it.each(["sent","missing","failed","blocked"])("keeps New independent of peer notification (%s)",async mode=>{
  const peer=peerChannel();
  if (mode==="missing") vi.stubGlobal("BroadcastChannel",undefined);
  if (mode==="failed") peer.post.mockImplementation(()=>{throw new Error("not connected");});
  const write=Storage.prototype.setItem;
  const spy=vi.spyOn(Storage.prototype,"setItem").mockImplementation(function(this:Storage,key,value) {
    if (key===peerKey && mode==="blocked") throw new Error("storage blocked");
    write.call(this,key,value);
  });
  try {
    render(fourth());
    const button=screen.getByRole("button",{name:"New conversation"});
    await waitFor(()=>expect(button).toBeEnabled());
    expect(spy.mock.calls.some(([key])=>key===peerKey)).toBe(false);
    fireEvent.click(button);
    await waitFor(()=>expect(spy.mock.calls.filter(([key])=>key===peerKey)).toEqual([
      [peerKey,mode==="sent" || mode==="blocked" ? "broadcast" : "refresh"],
    ]));
    expect(localStorage.getItem(peerKey)).toBeNull();
    expect(peer.post).toHaveBeenCalledTimes(mode==="missing"?0:1);
    send("Where does the bridge lead?");
    await screen.findByText("Reply saved.");
    expect(requests).toHaveLength(1);
    expect(requests[0].conversation_baseline.expected_pointer_revision).toBe(4);
  } finally {spy.mockRestore();}
});

it.each(["receiver","sender","both"])("follows a verified storage hint when the channel is missing at %s",async mode=>{
  const peer=peerChannel();
  if (mode!=="sender") vi.stubGlobal("BroadcastChannel",undefined);
  render(fourth());
  send("Imagine a traveler.");
  await screen.findByText("Reply saved.");
  const created=await switchFromAnotherTab();
  history.mockClear();
  await storageHint(created.conversation_id);
  await storageHint("refresh","unrelated");
  if (mode==="sender") await storageHint("broadcast");
  expect(history).not.toHaveBeenCalled();
  await storageHint(mode==="receiver" ? "broadcast" : "refresh");
  await storageHint(null);
  expect(history).toHaveBeenCalledTimes(1);
  expect(screen.queryByText("Reply 1")).toBeNull();
  expect(peer.post).not.toHaveBeenCalled();
  expect(requests).toHaveLength(1);
  send("Make the crossing dangerous.",true);
  await screen.findByText("Reply saved.");
  expect(requests).toHaveLength(2);
  expect(requests[1].conversation_baseline).toEqual({expected_active_conversation_id:created.conversation_id,
    expected_pointer_revision:4,observed_reply_id:null});
});

function switchFromAnotherTab() {
  return vi.mocked(postWorldAgentNewConversation).getMockImplementation()!("world",{
    schema:"dmb_agent_new_conversation_v1",command_id:crypto.randomUUID(),
    expected_active_conversation_id:thread,expected_pointer_revision:3,
  });
}

function returnToBuddy() {
  return act(async()=>{
    window.dispatchEvent(new Event("blur"));
    window.dispatchEvent(new Event("focus"));
  });
}

it("recovers a missed peer switch on return without waiting for a refusal",async()=>{
  vi.stubGlobal("BroadcastChannel",undefined);
  const view=render(shell("build"));
  send("Imagine a traveler.");
  await screen.findByText("Reply saved.");
  const composer=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(composer(),{target:{value:"Keep this Build draft."}});
  view.rerender(shell("plan"));
  const created=await switchFromAnotherTab();
  history.mockClear();
  await returnToBuddy();
  await waitFor(()=>expect(screen.queryByText("Reply 1")).toBeNull());
  expect(history).toHaveBeenCalledTimes(2);
  expect(String(history.mock.calls[0][0])).toContain("view=selection");
  expect(requests).toHaveLength(1);
  send("What could happen at dusk?",true);
  await screen.findByText("Reply saved.");
  expect(requests).toHaveLength(2);
  expect(requests[1].conversation_baseline).toEqual({expected_active_conversation_id:created.conversation_id,
    expected_pointer_revision:4,observed_reply_id:null});
  view.rerender(shell("build"));
  expect(composer()).toHaveValue("Keep this Build draft.");
});

it("checks again on return after a notified switch replaces the background conversation",async()=>{
  const peer=peerChannel();
  const focus=vi.spyOn(document,"hasFocus").mockReturnValue(true);
  try {
    render(fourth());
    send("Give me a clue.");
    await screen.findByText("Reply saved.");
    focus.mockReturnValue(false);
    fireEvent.blur(window);
    await switchFromAnotherTab();
    await peer.hint();
    await waitFor(()=>expect(screen.queryByText("Reply 1")).toBeNull());
    const latest=await switchFromAnotherTab();
    history.mockClear();
    focus.mockReturnValue(true);
    await act(async()=>{fireEvent.focus(window);});
    expect(history).toHaveBeenCalledTimes(2);
    send("Who arrived?",true);
    await screen.findByText("Reply saved.");
    expect(requests[1].conversation_baseline).toEqual({expected_active_conversation_id:latest.conversation_id,
      expected_pointer_revision:5,observed_reply_id:null});
  } finally {focus.mockRestore();}
});

it("checks only selection on return and ignores focus without leaving",async()=>{
  const focus=vi.spyOn(document,"hasFocus").mockReturnValue(true);
  try { render(fourth()); } finally { focus.mockRestore(); }
  await waitFor(()=>expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled());
  history.mockClear();
  fireEvent.focus(window);
  expect(history).not.toHaveBeenCalled();
  await returnToBuddy();
  fireEvent.focus(window);
  expect(history).toHaveBeenCalledTimes(1);
  expect(String(history.mock.calls[0][0])).toContain("view=selection");
});

it.each(["unavailable","late","typing"])("keeps Send independent of a return check (%s)",async mode=>{
  render(fourth());
  await waitFor(()=>expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled());
  const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  history.mockClear();
  let release!:()=>void;
  const pause=new Promise<void>(resolve=>{release=resolve;});
  if (mode==="typing") fireEvent.change(input,{target:{value:"My draft"}});
  else history.mockImplementationOnce(async()=>{
    if (mode==="unavailable") return respond({},503);
    await pause;
    return respond({...head,active_conversation_id:choiceKey,pointer_revision:4});
  });
  await returnToBuddy();
  expect(history).toHaveBeenCalledTimes(mode==="typing" ? 0 : 1);
  if (mode==="typing") expect(input).toHaveValue("My draft");
  send("Give me a clue.",true);
  await screen.findByText("Reply saved.");
  await act(async()=>release());
  expect(requests).toHaveLength(1);
  expect(requests[0].conversation_baseline.expected_active_conversation_id).toBe(thread);
  expect(screen.getByText("Reply 1")).toBeVisible();
});

it.each(placements)("refreshes idle %s from authorized history before a new submission",async place=>{
  const peer=peerChannel();
  render(placed(place));
  send("Imagine a traveler.");
  await screen.findByText("Reply saved.");
  const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  input.focus();
  history.mockClear();
  await peer.hint({conversation_id:choiceKey});
  expect(history).not.toHaveBeenCalled();
  await peer.hint();
  expect(screen.getByText("Reply 1")).toBeVisible();
  const created=await switchFromAnotherTab();
  await peer.hint();
  expect(screen.queryByText("Reply 1")).toBeNull();
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toHaveFocus();
  expect(history).toHaveBeenCalledTimes(2);
  expect(peer.post).not.toHaveBeenCalled();
  expect(requests).toHaveLength(1);
  send("What is on the bridge?",true);
  await screen.findByText("Reply saved.");
  expect(requests[1].conversation_baseline).toEqual({expected_active_conversation_id:created.conversation_id,
    expected_pointer_revision:4,observed_reply_id:null});
  expect(textBetween).not.toHaveBeenCalled();
});

it.each(["hint","reference only","refusal"])("recovers a peer switch despite a hidden workspace draft (%s)",async signal=>{
  const peer=peerChannel();
  const view=render(shell("build"));
  await waitFor(()=>expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled());
  await chooseGate();
  const composer=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  const draft=signal==="reference only" ? "" : "Keep this unfinished Build idea.";
  if (draft) fireEvent.change(composer(),{target:{value:draft}});
  const created=await switchFromAnotherTab();
  history.mockClear();
  if (signal!=="refusal") {
    await peer.hint();
    expect(history).not.toHaveBeenCalled();
    expect(composer()).toHaveValue(draft);
    expect(screen.getByRole("button",{name:"Remove reference Gate"})).toBeVisible();
  }
  view.rerender(signal==="hint" ? shell("plan") : fourth());
  expect(composer()).toHaveValue("");
  const refused="Only for my original conversation.";
  if (signal==="refusal") {
    vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
    vi.mocked(apiFetch).mockRejectedValueOnce(new LiveApiError("changed",409,{code:"conversation_changed"}));
    send(refused,true);
    await screen.findByText(/Buddy kept your unsent text/);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
    expect(vi.mocked(getWorldTurnOutcome).mock.calls[0][2]).toBe(thread);
  }
  await waitFor(()=>expect(history).toHaveBeenCalledTimes(1));
  expect(requests).toHaveLength(0);
  send("What could happen at dusk?",signal==="hint");
  await screen.findByText("Reply saved.");
  expect(requests).toHaveLength(1);
  expect(requests[0].conversation_baseline).toEqual({expected_active_conversation_id:created.conversation_id,
    expected_pointer_revision:4,observed_reply_id:null});
  expect(requests[0].authored_references).toBeUndefined();
  if (draft) expect(JSON.stringify(requests)).not.toContain(draft);
  expect(apiFetch).toHaveBeenCalledTimes(signal==="refusal"?2:1);
  view.rerender(shell("build"));
  expect(composer()).toHaveValue(draft);
  expect(screen.getByRole("button",{name:"Remove reference Gate"})).toBeVisible();
  if (signal==="refusal") {
    fireEvent.click(screen.getByText(/Unsent text from earlier conversations/));
    expect(screen.getAllByText(refused)).toHaveLength(1);
  }
});

it("keeps the selected empty draft on a peer refresh without inheriting a hidden reference",async()=>{
  const peer=peerChannel();
  const view=render(admittedSession());
  await waitFor(()=>expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled());
  await chooseGate();
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  view.rerender(admittedSession("run","world",false,false));
  fireEvent.change(input(),{target:{value:"Session idea"}});
  view.rerender(admittedSession());
  expect(input()).toHaveValue("Session idea");
  fireEvent.change(input(),{target:{value:""}});
  const created=await switchFromAnotherTab();
  const before=input();
  await peer.hint();
  await waitFor(()=>expect(before).not.toBeInTheDocument());
  expect(screen.queryByRole("button",{name:"Remove reference Gate"})).toBeNull();
  send("What might happen next?",true);
  await screen.findByText("Reply saved.");
  expect(requests).toHaveLength(1);
  expect(requests[0].conversation_baseline.expected_active_conversation_id).toBe(created.conversation_id);
  expect(requests[0].authored_references).toBeUndefined();
  fireEvent.click(screen.getByRole("button",{name:"Return to Adventure draft"}));
  expect(screen.getByRole("button",{name:"Remove reference Gate"})).toBeVisible();
});

it("retires an open picker before navigation can start another catalog read",async()=>{
  const objects=vi.mocked(getNativeGraphObjects);
  objects.mockImplementation(()=>new Promise(()=>{}));
  const view=render(fourth());
  fireEvent.click(screen.getByRole("button",{name:"@ Reference"}));
  await screen.findByRole("searchbox",{name:"Find an object"});
  expect(objects).toHaveBeenCalled();
  objects.mockClear();
  view.rerender(fourth(atlas,true,"players"));
  expect(screen.queryByRole("searchbox")).toBeNull();
  view.rerender(fourth());
  expect(screen.getByRole("button",{name:"@ Reference"})).toHaveAttribute("aria-expanded","false");
  expect(objects).not.toHaveBeenCalled();
  expect(getNativeSourceCatalog).not.toHaveBeenCalled();
});

it("defers a peer refresh until the reference search closes",async()=>{
  const peer=peerChannel();
  render(fourth());
  await waitFor(()=>expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled());
  vi.mocked(getNativeGraphObjects).mockImplementation(()=>new Promise(()=>{}));
  const trigger=screen.getByRole("button",{name:"@ Reference"});
  trigger.focus();
  fireEvent.click(trigger);
  const search=await screen.findByRole("searchbox",{name:"Find an object"});
  expect(search).toHaveFocus();
  fireEvent.change(search,{target:{value:"Gate"}});
  history.mockClear();
  await peer.hint();
  expect(history).not.toHaveBeenCalled();
  expect(search).toHaveValue("Gate");
  expect(search).toHaveFocus();
  fireEvent.keyDown(search,{key:"Escape"});
  await waitFor(()=>expect(history).toHaveBeenCalled());
  expect(screen.queryByRole("searchbox")).toBeNull();
  expect(requests).toHaveLength(0);
});

it("keeps a draft and its submission on the original selection when a peer read arrives late",async()=>{
  const peer=peerChannel();
  render(fourth());
  const button=screen.getByRole("button",{name:"New conversation"});
  await waitFor(()=>expect(button).toBeEnabled());
  let release!:()=>void;
  const pause=new Promise<void>(resolve=>{release=resolve;});
  history.mockImplementationOnce(async()=>{
    await pause;
    return respond({schema:"dmb_active_conversation_messages_v5",world_id:scope.world,
      active_conversation_id:choiceKey,conversation_id:choiceKey,conversation_state:"active",
      pointer_revision:4,messages:[],next_before_sequence:null});
  });
  await peer.hint();
  const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input,{target:{value:"The gate is blue."}});
  await act(async()=>release());
  history.mockClear();
  await peer.hint();
  expect(history).not.toHaveBeenCalled();
  expect(input).toHaveValue("The gate is blue.");
  fireEvent.keyDown(input,{key:"Enter"});
  await screen.findByText("Reply saved.");
  expect(requests).toHaveLength(1);
  expect(requests[0].conversation_baseline.expected_active_conversation_id).toBe(thread);
});

it.each(["choice","search"] as const)("preserves a blurred %s draft across a delayed peer refresh",async mode=>{
  const peer=peerChannel();
  effect=mode;
  render(shell("build"));
  send("Who is watching?");
  const field=await screen.findByRole("textbox",{name:mode==="choice"?"Your answer":"Search hint"});
  let release!:()=>void;
  const wait=new Promise<void>(resolve=>{release=resolve;});
  history.mockImplementationOnce(async()=>{
    await wait;
    return respond({schema:"dmb_active_conversation_messages_v5",world_id:scope.world,
      active_conversation_id:choiceKey,conversation_id:choiceKey,conversation_state:"active",
      pointer_revision:4,messages:[],next_before_sequence:null});
  });
  await peer.hint();
  field.focus();
  fireEvent.change(field,{target:{value:"The baker"}});
  field.blur();
  await act(async()=>release());
  history.mockClear();
  await peer.hint();
  expect(history).not.toHaveBeenCalled();
  expect(field).toBeVisible();
  expect(field).toHaveValue("The baker");
  expect(requests).toHaveLength(1);
  fireEvent.change(field,{target:{value:""}});
  await waitFor(()=>expect(history).toHaveBeenCalledTimes(1));
});

it("keeps the pending reply and queued follow-up on the original selection",async()=>{
  const peer=peerChannel();
  let release!:()=>void;
  barrier=new Promise<void>(resolve=>{release=resolve;});
  render(shell("plan"));
  send("A bridge in fog.");
  await waitFor(()=>expect(requests).toHaveLength(1));
  history.mockClear();
  await peer.hint();
  send("Give me a twist.",true);
  expect(history).not.toHaveBeenCalled();
  await act(async()=>release());
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests.map(r=>r.conversation_baseline.expected_active_conversation_id)).toEqual([thread,thread]);
});

const head = {schema:"dmb_active_conversation_selection_v1",world_id:"world",active_conversation_id:thread,
  pointer_revision:3,next_turn_sequence:1};
function respond(data:unknown,status=200) {
  return {response:Response.json(data,{status})} as Awaited<ReturnType<typeof authenticatedApiFetch>>;
}
it.each([true,false])("keeps sending through broken history with fourth workspace %s",async registered=>{
  const view=render(registered ? fourth() : shell("play",false));
  send("The roof is a garden.",registered);
  await screen.findByText("Reply saved.");
  expect(history.mock.calls.some(([url])=>String(url).includes("view=selection"))).toBe(false);
  view.unmount();
  let release!:()=>void;
  const wait=new Promise<void>(resolve=>{release=resolve;});
  history.mockImplementation(async url=>{
    if (String(url).includes("view=selection")) return respond({...head,next_turn_sequence:2});
    if (!String(url).includes("before_sequence=2")) return respond({},503);
    await wait;
    return respond({schema:"dmb_active_conversation_messages_v5",world_id:"world",conversation_state:"active",
      active_conversation_id:thread,conversation_id:thread,pointer_revision:3,
      messages:saved.slice(0,1),next_before_sequence:null});
  });
  render(registered ? fourth() : shell("play",false));
  send("What grows there?",!registered);
  await screen.findByText("Reply 2");
  expect(requests[1].conversation_baseline).toEqual({expected_active_conversation_id:thread,
    expected_pointer_revision:3,observed_reply_id:null});
  send("What would the gardener hide?",registered);
  await screen.findByText("Reply 3");
  expect(requests[2].conversation_baseline.observed_reply_id).toBe(saved[1].turn_id);
  expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled();
  fireEvent.focus(window);
  await act(async()=>release());
  await screen.findByText("Reply 1");
  expect(screen.getAllByRole("listitem")).toHaveLength(3);
  expect(requests).toHaveLength(3);
  expect(textBetween).not.toHaveBeenCalled();
});

it("keeps a competing selection out of New conversation until both identity and revision match",async()=>{
  render(fourth());
  const button=screen.getByRole("button",{name:"New conversation"});
  await waitFor(()=>expect(button).toBeEnabled());
  let competing=true;
  history.mockImplementation(async url=>{
    if (!String(url).includes("view=selection")) return respond({},503);
    if (!vi.mocked(postWorldAgentNewConversation).mock.calls.length) return respond(head);
    const created=await vi.mocked(postWorldAgentNewConversation).mock.results[0]!.value;
    return respond({...head,active_conversation_id:competing ? thread : created.conversation_id,pointer_revision:4});
  });
  fireEvent.click(button);
  send("The birds have gone.");
  await screen.findByText(/couldn’t confirm the switch/);
  send("What replaces them?",true);
  expect(requests).toHaveLength(0);
  competing=false;
  fireEvent.focus(window);
  await screen.findByText("Reply 2");
  expect(postWorldAgentNewConversation).toHaveBeenCalledOnce();
  const created=await vi.mocked(postWorldAgentNewConversation).mock.results[0]!.value;
  expect(requests.map(r=>r.conversation_baseline.expected_active_conversation_id))
    .toEqual([created.conversation_id,created.conversation_id]);
});

it("drops a late selection read on account retirement",async()=>{
  let release!:()=>void;
  const pending=new Promise<void>(resolve=>{release=resolve;});
  history.mockImplementation(async url=>{
    if (!String(url).includes("view=selection")) return respond({},503);
    await pending;
    return respond(head);
  });
  const view=render(shell("plan"));
  send("The secret is in the tower.");
  await waitFor(()=>expect(history.mock.calls.some(([url])=>String(url).includes("view=selection"))).toBe(true));
  scope.subject="someone-else";
  view.rerender(shell("build"));
  await act(async()=>release());
  expect(requests).toHaveLength(0);
  expect(screen.queryByText("The secret is in the tower.")).toBeNull();
});

it("isolates a stalled history read from a verified send",async()=>{
  vi.useFakeTimers();
  try {
    history.mockImplementation(async url=>String(url).includes("view=selection") ? respond(head) : new Promise(()=>{}));
    render(fourth());
    send("What do the crows want?");
    await act(async()=>vi.advanceTimersByTimeAsync(2_000));
    expect(screen.getByText("Reply saved.")).toBeVisible();
    expect(requests).toHaveLength(1);
  } finally { vi.useRealTimers(); }
});

it.each([401,403,503])("preserves unsent text when scope cannot be verified after HTTP %s",async status=>{
  history.mockImplementation(async url=>String(url).includes("view=selection")
    ? respond({...head,world_id:"foreign"}) : respond({},status));
  render(fourth());
  send("First idea.");
  await act(async()=>{});
  send("Keep the second one.",true);
  await act(async()=>{});
  expect(history.mock.calls.some(([url])=>String(url).includes("view=selection"))).toBe(status===503);
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
  expect(requests).toHaveLength(0);
});

it.each([true,false])("accepts a fourth workspace through the World layout and restores the thread (Enter %s)",async enter=>{
  const view=render(fourth());
  send("A house on stilts.",enter);
  await screen.findByText("Reply saved.");
  view.rerender(shell("plan"));
  send("Correction. It floats.",!enter);
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  view.unmount();
  render(fourth());
  expect(await screen.findByText("Reply 2")).toBeVisible();
  send("Where could it land?",enter);
  await waitFor(()=>expect(requests).toHaveLength(3));
  expect(requests.map(r=>r.surface.surface_id)).toEqual(["workspace","plan","workspace"]);
  expect(requests[0].surface.instance_id).toBe("atlas");
  expect(new Headers(vi.mocked(apiFetch).mock.calls[0][1]?.headers).has("X-Buddy-Draft-Stream")).toBe(false);
  expect(requests[2].conversation_baseline.observed_reply_id).toBe(saved[1].turn_id);
});

it.each(["throws","retired","changed route","current"])("bounds a fourth workspace reader when %s",async mode=>{
  const excerpt={title:"Map",text:"Secret island",selection:"island",truncated:false};
  const read=vi.fn(()=>{
    if(mode==="throws") throw Error("Reader unavailable");
    return excerpt;
  });
  const binding={...atlas,draftReader:{current:()=>true,read}};
  const view=render(fourth(binding));
  send("A name for a ship?");
  await screen.findByText("Reply saved.");
  expect(read).not.toHaveBeenCalled();
  expect(new Headers(vi.mocked(apiFetch).mock.calls[0][1]?.headers).get("X-Buddy-Draft-Stream")).toBe("1");
  let release!:()=>void;
  requestDraft=new Promise(resolve=>{release=resolve;});
  send("Read the map.",true);
  await waitFor(()=>expect(requests).toHaveLength(2));
  if(mode==="changed route") view.rerender(fourth(binding,true,"players"));
  if(mode==="retired") {
    view.rerender(shell("plan"));
    view.rerender(fourth(binding));
  }
  await act(async()=>release());
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(read).toHaveBeenCalledTimes(mode==="retired" || mode==="changed route"?0:1);
  expect(drafts).toEqual([mode==="current"?excerpt:null]);
  requestDraft=undefined;
  send("Another option?");
  await screen.findByText("Reply 3");
});

it("restores separate Prep and registered drafts after a healthy reload",async()=>{
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  const view=render(shell("plan"));
  fireEvent.change(input(),{target:{value:"Unsent Prep."}});
  view.rerender(fourth());
  fireEvent.change(input(),{target:{value:"Unsent Atlas."}});
  view.rerender(fourth(atlas,true,"players"));
  expect(input()).toHaveValue("");
  fireEvent.change(input(),{target:{value:"Same instance, other route."}});
  view.unmount();
  const restored=render(fourth());
  expect(input()).toHaveValue("Unsent Atlas.");
  restored.rerender(shell("plan"));
  expect(input()).toHaveValue("Unsent Prep.");
  restored.rerender(fourth(atlas,true,"players"));
  expect(input()).toHaveValue("Same instance, other route.");
  await act(async()=>{});
  expect(requests).toHaveLength(0);
});

it("keeps a submitted draft cleared when admission precedes thread confirmation",async()=>{
  const create=vi.mocked(postWorldAgentNewConversation);
  const confirm=create.getMockImplementation()!;
  let accept!:()=>void;
  const pause=new Promise<void>(resolve=>{accept=resolve;});
  create.mockImplementationOnce(async(...args)=>{await pause;return confirm(...args);});
  const view=render(fourth(atlas,false));
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input(),{target:{value:"Once only."}});
  const button=screen.getByRole("button",{name:"New conversation"});
  await waitFor(()=>expect(button).toBeEnabled());
  fireEvent.click(button);
  fireEvent.keyDown(input(),{key:"Enter"});
  expect(input()).toHaveValue("");
  view.rerender(fourth());
  expect(input()).toHaveValue("");
  await act(async()=>accept());
  await screen.findByText("Reply saved.");
  expect(requests.map(r=>r.message)).toEqual(["Once only."]);
  expect(input()).toHaveValue("");
  view.unmount();
  render(fourth());
  expect(input()).toHaveValue("");
  await act(async()=>{});
});

it("binds typing to the first admitted instance across same-route changes and reload",async()=>{
  const other=registerWorkspace("user:gm","world","other");
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  const type=(value:string)=>fireEvent.change(input(),{target:{value}});
  const view=render(fourth());
  type("Older Atlas thought.");
  view.rerender(fourth(atlas,false));
  type("While loading.");
  view.rerender(fourth());
  expect(input()).toHaveValue("While loading.");
  type("Finished in Atlas.");
  view.rerender(fourth(other));
  expect(input()).toHaveValue("");
  type("Other thought.");
  view.unmount();

  const restored=render(fourth());
  expect(input()).toHaveValue("Finished in Atlas.");
  fireEvent.keyDown(input(),{key:"Enter"});
  await screen.findByText("Reply saved.");
  expect(input()).toHaveValue("Older Atlas thought.");
  restored.rerender(fourth(other));
  expect(input()).toHaveValue("Other thought.");
  expect(requests.map(r=>[r.message,r.surface.instance_id])).toEqual([["Finished in Atlas.","atlas"]]);
});

it("isolates workspace drafts from route admission even for identical instance names",()=>{
  const view=render(shell("plan",false));
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input(),{target:{value:"An unsent Prep thought."}});
  view.rerender(fourth(registerWorkspace("user:gm","world","admission-plan")));
  expect(input()).toHaveValue("");
  view.rerender(shell("plan"));
  expect(input()).toHaveValue("An unsent Prep thought.");
});

it("keeps conversation when the workspace registration is pending, foreign or mislabelled",async()=>{
  const reader={current:vi.fn(()=>true),read:vi.fn()};
  const binding={...atlas,draftReader:reader};
  const view=render(fourth(binding,false));
  send("One");
  await screen.findByText("Reply 1");
  for(const invalid of [{...binding,account:"user:other"},{...binding,world:"elsewhere"},
    {...binding,origin:{surface:"plan" as const,instance:"wrong"}}]) {
    view.rerender(fourth(invalid));
    const count=requests.length+1;
    send("Follow up "+count,true);
    await screen.findByText("Reply "+count);
  }
  for(const request of requests) {
    expect(request.surface).toEqual({surface_id:"workspace",instance_id:"admission-combat"});
    expect(request.origin_work).toBeUndefined();
  }
  expect(reader.current).not.toHaveBeenCalled();
  expect(reader.read).not.toHaveBeenCalled();
  expect(requests).toHaveLength(4);
});


it("restores two choices in one document and submits only the chosen key from another workspace",async()=>{
  effect="choice";
  const view=render(shell("build"));
  send("Compare the accounts.");
  await screen.findByRole("group",{name:"Which watcher?"});
  view.unmount();
  const question_turn=saved[0].turn_id;
  saved[0].user_question={question_turn,mode:"choose",surfaces:["build","workspace"],
    prompt:"Which account?",preview:"City chronicle",consequence:"Choosing updates that account.",
    choices:[crypto.randomUUID(),choiceKey].map((key,i)=>({key,name:"Chronicle",kind:"excerpt",
      detail:i?"The crossing":"The founding",view:{path:"/build",parameter:"documentId",id:"city"}}))};
  effect=undefined;
  render(fourth());
  const pick=await screen.findByRole("button",{name:/Chronicle excerpt · The crossing/});
  const links=screen.getAllByRole("link",{name:/View Chronicle/});
  expect(links).toHaveLength(2);
  expect(links[0].getAttribute("href")).toBe(links[1].getAttribute("href"));
  fireEvent.click(pick);
  await waitFor(()=>expect(requests).toHaveLength(2));
  expect(requests[1].message).toBe("Chronicle · excerpt · The crossing");
  expect(requests[1].conversation_baseline.question_answer).toEqual({question_turn,action:"select",key:choiceKey});
});

it("answers a retained Adventure sheet choice from a fourth workspace without a false View link",async()=>{
  effect="choice";
  const view=render(shell("plan"));
  send("Prepare the combat.");
  await screen.findByRole("group",{name:"Which watcher?"});
  view.unmount();
  const question_turn=saved[0].turn_id;
  saved[0].user_question={question_turn,mode:"choose",surfaces:["plan","workspace"],
    prompt:"Which saved sheet should I use?",preview:"Two Wardens",consequence:"Choosing prepares combat.",
    choices:[choiceKey,crypto.randomUUID()].map((key,i)=>({key,name:i?"Wardens":"Warden",
      kind:"saved sheet",detail:"",view:null}))};
  effect="roster";
  render(fourth());
  const pick=await screen.findByRole("button",{name:"Warden saved sheet"});
  expect(screen.queryByRole("link",{name:/View/})).toBeNull();
  fireEvent.click(pick);
  await screen.findByText("Created a roster with 8 combatants.");
  expect(requests[1].message).toBe("Warden · saved sheet");
  expect(requests[1].conversation_baseline.question_answer).toEqual({question_turn,action:"select",key:choiceKey});
  expect(requests[1].origin_work).toBeUndefined();
});

it.each(["select","cancel","search","apply","text","reject"] as const)("answers a recovered question across origins with %s",async action=>{
  effect=action==="apply"?"preview":action==="search"?"search":"choice";
  loseTerminal=action==="select";
  const view=render(shell("plan",true,false));
  send("Who watches the tower?");
  await screen.findByRole("group",{name:"Which watcher?"});
  const question_turn=saved[0].turn_id;
  effect=undefined;
  view.rerender(shell("play"));
  expect(screen.queryByRole("group",{name:"Which watcher?"})).toBeNull();
  send("Give me an idea.",true);
  await screen.findByText("Reply 2");
  expect(requests[1].conversation_baseline.question_answer).toBeUndefined();
  view.rerender(shell("build"));
  if (action==="cancel") {
    view.unmount();
    render(shell("build"));
  }
  await screen.findByRole("group",{name:"Which watcher?"});
  const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input,{target:{value:"My unsent thought."}});
  if (action==="text" || action==="search") {
    fireEvent.change(screen.getByRole("textbox",{name:action==="text"?"Your answer":"Search hint"}),
      {target:{value:"The baker"}});
  }
  const submit=screen.getByRole("button",{name:{select:/Elira Vale/,reject:"None of these",cancel:"Cancel request",search:"Search again",text:"Send answer",apply:"Apply"}[action]});
  fireEvent.click(submit);
  fireEvent.click(submit);
  expect(input).toHaveValue("My unsent thought.");
  await screen.findByText("Reply 3");
  await waitFor(()=>expect(screen.queryByRole("group",{name:"Which watcher?"})).toBeNull());
  expect(requests).toHaveLength(3);
  expect(requests[2].surface.surface_id).toBe("build");
  expect(requests[2].conversation_baseline).toEqual({
    expected_active_conversation_id:thread,expected_pointer_revision:3,observed_reply_id:saved[1].turn_id,
    question_answer:{question_turn,action,...(action==="select"?{key:choiceKey}:{})},
  });
  expect(new Headers(vi.mocked(apiFetch).mock.calls.at(-1)![1]?.headers).has("X-Buddy-Draft-Stream")).toBe(false);
  expect(textBetween).not.toHaveBeenCalled();
});

it("isolates a refused choice and accepts a follow-up while the next answer is pending",async()=>{
  effect="choice";
  const view=render(shell("plan"));
  send("Who is on watch?");
  const cancel=await screen.findByRole("button",{name:"Cancel request"});
  effect=undefined;
  vi.mocked(apiFetch).mockRejectedValueOnce(new LiveApiError("denied",403,{code:"question_denied"}));
  fireEvent.click(cancel);
  await screen.findByText("Buddy couldn’t use that answer here. No action was taken.");
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  view.rerender(shell("build"));
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  loseTerminal=true;
  fireEvent.click(screen.getByRole("button",{name:/Elira Vale/}));
  await screen.findByText("Reply 2");
  expect(screen.getByRole("button",{name:"Cancel request"})).toBeDisabled();
  view.rerender(shell("play"));
  send("What might go wrong?",true);
  expect(requests).toHaveLength(2);
  await act(async()=>release());
  await screen.findByText("Reply 3");
  view.rerender(shell("plan"));
  expect(screen.queryByRole("group",{name:"Which watcher?"})).toBeNull();
  expect(requests.map(r=>r.conversation_baseline.question_answer?.action)).toEqual([undefined,"select",undefined]);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
});

it.each(["stream","json","outage","empty"])("recovers future sends after a confirmed %s pointer conflict without redirecting the refused turn",async mode=>{
  const regular=history.getMockImplementation()!;
  if (mode==="empty") history.mockImplementation(async()=>respond({
    schema:"dmb_active_conversation_messages_v5",world_id:"world",conversation_state:"absent",
    active_conversation_id:null,conversation_id:null,pointer_revision:3,messages:[],next_before_sequence:null,
  }));
  const view=render(shell("build"));
  await waitFor(()=>expect(screen.getByRole("button",{name:"New conversation"})).toBeEnabled());
  const outcome=vi.mocked(getWorldTurnOutcome);
  if (mode==="outage") outcome.mockRejectedValueOnce(new Error("Unavailable"));
  outcome.mockResolvedValue({status:"unseen"});
  const created=await vi.mocked(postWorldAgentNewConversation).getMockImplementation()!("world",{
    schema:"dmb_agent_new_conversation_v1",command_id:crypto.randomUUID(),
    expected_active_conversation_id:thread,expected_pointer_revision:3,
  });
  history.mockImplementation(regular);
  let rejected!:DiscussionRequest;
  vi.mocked(apiFetch).mockImplementationOnce(async(_path,init,decode,dispatch)=>{
    rejected=JSON.parse(String(init?.body));
    dispatch!();
    const detail={code:"conversation_changed"};
    if (mode==="json") throw new LiveApiError("changed",409,detail);
    const data={schema:"dmb_build_turn_stream_v1",client_turn_id:rejected.turn_id,kind:"error",status:409,detail};
    return decode!(new Response("data: "+JSON.stringify(data)+"\n\n",{headers:{"Content-Type":"text/event-stream"}}),()=>{});
  });
  if(mode==="json") await chooseGate();
  send("Keep this on the first thread.",true);
  if (mode==="outage") {
    await screen.findByText("Buddy couldn’t check the saved reply.");
    expect(screen.getByText("Keep this on the first thread.")).toBeVisible();
    fireEvent.focus(window);
  }
  await screen.findByText(/Buddy kept your unsent text/);
  expect(outcome.mock.calls[0].slice(0,3)).toEqual(["world",rejected.turn_id,mode==="empty"?null:thread]);
  expect(screen.queryByText("Check reply")).toBeNull();
  expect(apiFetch).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByText(/Unsent text from earlier conversations/));
  expect(screen.getAllByText("Keep this on the first thread.")).toHaveLength(1);
  if(mode==="json") expect(await screen.findByRole("region",{name:"Unsent references"})).toHaveTextContent("@Gate");
  view.rerender(shell("play"));
  send("Imagine a moonlit garden.");
  await screen.findByText("Reply saved.");
  expect(requests).toHaveLength(1);
  expect(requests[0].turn_id).not.toBe(rejected.turn_id);
  expect(requests[0].conversation_baseline).toEqual({expected_pointer_revision:4,
    expected_active_conversation_id:created.conversation_id,observed_reply_id:null});
  expect(textBetween).not.toHaveBeenCalled();
});

it.each(["choice","search"] as const)("retains a submitted %s once after refusal and refreshes the destination",async mode=>{
  effect=mode;
  render(shell("plan"));
  send("Who keeps watch?");
  const field=await screen.findByRole("textbox",{name:mode==="choice"?"Your answer":"Search hint"});
  fireEvent.change(field,{target:{value:"The baker"}});
  const created=await vi.mocked(postWorldAgentNewConversation).getMockImplementation()!("world",{
    schema:"dmb_agent_new_conversation_v1",command_id:crypto.randomUUID(),
    expected_active_conversation_id:thread,expected_pointer_revision:3,
  });
  effect=undefined;
  vi.mocked(apiFetch).mockRejectedValueOnce(new LiveApiError("Changed",409,{code:"conversation_changed"}));
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"unseen"});
  fireEvent.click(screen.getByRole("button",{name:mode==="choice"?"Send answer":"Search again"}));
  await screen.findByText(/Buddy kept your unsent text/);
  fireEvent.click(screen.getByText(/Unsent text from earlier conversations/));
  expect(screen.getAllByText("The baker")).toHaveLength(1);
  send("What happens tomorrow?");
  await screen.findByText("Reply 2");
  expect(requests[1].conversation_baseline.expected_active_conversation_id).toBe(created.conversation_id);
  expect(requests[1].conversation_baseline.question_answer).toBeUndefined();
});

it("retires a stale answer without resubmitting it or losing the next Send",async()=>{
  effect="choice";
  render(shell("plan"));
  send("Who is on watch?");
  const cancel=await screen.findByRole("button",{name:"Cancel request"});
  effect=undefined;
  vi.mocked(apiFetch).mockRejectedValueOnce(new LiveApiError("stale",409,{code:"question_answer_stale"}));
  fireEvent.click(cancel);
  await screen.findByText("That question has already changed. No action was taken.");
  expect(screen.queryByRole("button",{name:"Cancel request"})).toBeNull();
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  send("What happens at dawn?",true);
  await screen.findByText("Reply 2");
  expect(requests[1].conversation_baseline.question_answer).toBeUndefined();
});

it.each(["original","context","unrelated","too long","ambiguous","changed quote","wrong record","wrong turn"])("opens only the exact session citation after reload (%s)",async mode=>{
  const fixture=await savedCitationPreviewFixture("workspace");
  const answer="The ferryman joined the fight.", quote="The ferryman fought beside Névé.";
  const record={world_id:"world",read_id:crypto.randomUUID(),record_sha256:"b".repeat(64),
    title:"River crossing",source:"scene_note" as const,ended_at:"2026-10-16T12:45:00+00:00"};
  cited={...fixture,answer,preview:{...fixture.preview,native_body_citations:[],answer_segments:[
    {...record,kind:"session_record_claim",text:answer,quote_sha256:await nativeTextDigest(quote)}
  ]}};
  const view=render(placed("fourth"));
  send("Who fought?");
  await screen.findByText("Reply saved.");
  const button=()=>screen.findByRole("button",{name:"Read Session note · River crossing · 2026-10-16"});
  expect(await button()).toBeVisible();
  view.unmount();
  render(shell("build"));
  const open=await button(),turn=saved[0].turn_id;
  const evidence={...record,turn_id:turn,segment_index:0,quote};
  const before="The boat arrived. ", after="\nThe scout stayed.";
  vi.mocked(apiFetch).mockResolvedValueOnce({...evidence,
    ...(mode==="context"?{passage_context:before+quote+after}:
        mode==="unrelated"?{passage_context:before}:mode==="too long"?{passage_context:quote+"a".repeat(256)}:
        mode==="ambiguous"?{passage_context:quote+quote}:{}),
    ...(mode==="changed quote"?{quote:"Other text."}:mode==="wrong record"?{record_sha256:"c".repeat(64)}:
        mode==="wrong turn"?{turn_id:crypto.randomUUID()}:{})});
  fireEvent.click(open);
  if(mode==="original")expect(await screen.findByText(quote)).toBeVisible();
  else if(mode==="context"){
    const mark=await screen.findByText(quote,{selector:"mark"});
    expect(mark).toBeVisible();
    expect(mark.parentElement?.textContent).toBe(before+quote+after);
  }
  else {
    expect(await screen.findByText(/The exact cited passage is unavailable/)).toBeVisible();
    expect(screen.queryByText(quote)).toBeNull();
    expect(screen.queryByText("Other text.")).toBeNull();
  }
  expect(apiFetch).toHaveBeenLastCalledWith(`/api/live/agent/worlds/world/conversation/turns/${turn}/session-records/0/${record.read_id}?include_context=true`);
  expect(screen.getAllByText(answer)).toHaveLength(1);
  cited=undefined;
  send("Which threats could return?",true);
  await screen.findByText("Reply 2");
  expect(requests[1].conversation_baseline.observed_reply_id).toBe(turn);
});

it.each(["build","plan","play","fourth"] as const)("reopens the original %s source after navigation and reload",async place=>{
  const fixture=await savedCitationPreviewFixture(place==="fourth"?"workspace":place);
  cited=fixture;
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  const lost=place==="build" || place==="fourth";
  loseTerminal=lost;
  const view=render(placed(place));
  send("What happened to the bridge?");
  await screen.findByText(fixture.answer);
  const currentRow = () => screen.getByText("What happened to the bridge?").closest("li")!;
  expect(currentRow().dataset.conversationState).toBe("local");
  expect(currentRow().dataset.conversationSequence).toBeUndefined();
  expect(currentRow().querySelector("[data-conversation-reply]")).toHaveTextContent(fixture.answer);
  view.rerender(shell(place==="play"?"plan":"play"));
  await act(async()=>release());
  await screen.findByText("Reply saved.");
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(lost?1:0);
  const turn=String(saved[0].turn_id);
  const read=vi.mocked(getAgentNativeBodyExcerpt);
  read.mockResolvedValue({schema:"dmb_agent_native_body_excerpt_read_v2",world_id:"world",
    turn_id:turn,citation_index:0,citation:fixture.citation,content:fixture.body,display_label:"Bridge recap"});
  async function verify(count:number) {
    const open=await screen.findByRole("button",{name:"Read source · Full document"});
    expect(screen.getAllByText(fixture.answer)).toHaveLength(1);
    const row = currentRow();
    expect(row.dataset.conversationState).toBe("completed");
    expect(row.dataset.conversationSequence).toBe(String(saved[0].sequence));
    expect(row.querySelector("[data-conversation-request]")).toHaveTextContent("What happened to the bridge?");
    expect(row.querySelector("[data-conversation-reply]")).toContainElement(open);
    expect(read).toHaveBeenCalledTimes(count-1);
    fireEvent.click(open);
    const passage = await screen.findByText(fixture.body);
    expect(row.querySelector("[data-conversation-reply]")).toContainElement(passage);
    expect(read).toHaveBeenCalledTimes(count);
    expect(read).toHaveBeenLastCalledWith("world",turn,0);
  }
  await verify(1);
  view.unmount();
  render(shell("build"));
  await verify(2);
  cited=undefined;
  send("What could replace it?",true);
  await screen.findByText("Reply 2");
  expect(requests).toHaveLength(2);
  expect(requests[1].conversation_baseline.observed_reply_id).toBe(turn);
});

it.each([false,true])("clears cited text on tab hiding, including an in-flight read (%s)",async pending=>{
  const fixture=await savedCitationPreviewFixture("plan");
  cited=fixture;
  render(shell("plan"));
  send("What happened here?");
  const open=await screen.findByRole("button",{name:"Read source · Full document"});
  const read=vi.mocked(getAgentNativeBodyExcerpt);
  const result={schema:"dmb_agent_native_body_excerpt_read_v2" as const,world_id:"world",turn_id:String(saved[0].turn_id),
    citation_index:0,citation:fixture.citation,content:fixture.body,display_label:"Bridge recap"};
  let release!:()=>void;
  const wait=new Promise<void>(resolve=>{release=resolve;});
  read.mockImplementationOnce(async()=>{if(pending)await wait;return result;}).mockResolvedValue(result);
  fireEvent.focus(open);
  fireEvent.mouseEnter(open);
  await act(async()=>{});
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(open);
  await waitFor(()=>expect(read).toHaveBeenCalledTimes(1));
  if(!pending)await screen.findByText(fixture.body);
  const hidden=vi.spyOn(document,"hidden","get").mockReturnValue(true);
  try {
    fireEvent(document,new Event("visibilitychange"));
    expect(screen.queryByRole("button",{name:"Close section"})).toBeNull();
    await act(async()=>release());
    expect(screen.queryByText(fixture.body)).toBeNull();
    expect(screen.getByText(fixture.answer)).toBeVisible();
    hidden.mockReturnValue(false);
    fireEvent(document,new Event("visibilitychange"));
    expect(read).toHaveBeenCalledTimes(1);
    fireEvent.click(open);
    await screen.findByText(fixture.body);
    expect(read).toHaveBeenCalledTimes(2);
  } finally { hidden.mockRestore(); }
});

it("keeps the reply and next Send when source metadata belongs to another surface",async()=>{
  cited=await savedCitationPreviewFixture("play");
  render(shell("build"));
  send("What happened here?");
  await screen.findByText("Reply saved.");
  expect(screen.getByText(cited.answer)).toBeVisible();
  expect(screen.queryByRole("button",{name:/Read source/})).toBeNull();
  cited=undefined;
  send("What could replace it?");
  await screen.findByText("Reply 2");
  expect(getAgentNativeBodyExcerpt).not.toHaveBeenCalled();
});

it.each([false,true])("refreshes only the confirmed card and keeps its historical count after reload (lost terminal %s)",async lost=>{
  const card={worldId:"world",documentId:thread,sceneId:"scene:gate",sceneTitle:"Gate",
    canCreate:false,objectRevision:null,contentSha256:null};
  const read=vi.spyOn(templates,"getSceneTemplate").mockResolvedValue(null);
  try {
    render(<><CardCombatLink context={card}/><CardCombatLink context={{...card,sceneId:"scene:sibling"}}/></>);
    expect(read).toHaveBeenCalledTimes(2);
    read.mockClear();
    effect="roster";
    loseTerminal=lost;
    let release!:()=>void;
    barrier=new Promise(resolve=>{release=resolve;});
    const view=render(shell("plan"));
    send("Prepare the combat.",lost);
    await screen.findByText("Reply 1");
    view.rerender(shell("build"));
    expect(read).not.toHaveBeenCalled();
    // A subsequent manual addition belongs on the live card only.
    read.mockResolvedValue({scene_present:true,
      binding:{schema_version:"dmb_scene_template_binding_v1",world_id:"world",encounter_id:choiceKey,
        origin:{document_id:thread,scene_id:"scene:gate"}},
      encounter:{world_id:"world",encounter_id:choiceKey,draft:{entities:Array(9).fill({})}},
    } as templates.SceneTemplateView);
    await act(async()=>release());
    const summary="Created a roster with 8 combatants.";
    await screen.findByText(summary);
    expect(await screen.findByRole("link",{name:"Open combat (9)"})).toHaveAttribute("href","/combat?world=world&encounter="+choiceKey);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(lost?1:0);
    expect(read).toHaveBeenCalledWith({worldId:"world",documentId:thread,sceneId:"scene:gate"});
    view.unmount();
    render(fourth());
    await screen.findByText(summary);
    expect(screen.queryByRole("button",{name:"Undo"})).toBeNull();
    effect=undefined;
    send("What might they do?",!lost);
    await screen.findByText("Reply 2");
    expect(requests).toHaveLength(2);
    expect(read).toHaveBeenCalledTimes(1);
  } finally { read.mockRestore(); }
});

it.each(["graph","passage"] as const)("keeps the original %s receipt and Undo across navigation and reload",async kind=>{
  effect=kind;
  const matching=vi.fn(), other=vi.fn();
  onTestFinished(watchDocumentReceipts("world",thread,matching));
  onTestFinished(watchDocumentReceipts("world",choiceKey,other));
  onTestFinished(watchDocumentReceipts("other",thread,other));
  loseTerminal=kind==="graph";
  const view=render(shell("build"));
  send("Record the change.");
  await screen.findByText("Reply saved.");
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(kind==="graph"?1:0);
  const turn=String(saved[0].turn_id);
  expect(matching).toHaveBeenCalledTimes(kind==="passage"?1:0);
  const link=kind==="graph"?"Open saved relationship":"Open saved passage in Watch ↗";
  expect(screen.getByRole("link",{name:link})).toHaveAttribute("href",kind==="graph"
    ? "/graph?world=world&edge=fact" : "/build?world=world&documentId="+thread+"&savedPassage="+turn);
  view.rerender(shell("play"));
  fireEvent.click(screen.getByText("View changes"));
  expect(screen.getByText("Elira watches the tower.")).toBeVisible();
  view.unmount();
  render(fourth());
  const undo=await screen.findByRole("button",{name:"Undo"});
  const inverse={operation_id:crypto.randomUUID(),receipt:"confirmed"};
  history.mockResolvedValueOnce({response:Response.json({turn_id:turn,undo:inverse})} as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  fireEvent.click(undo);
  await screen.findByText("Undone");
  expect(history).toHaveBeenCalledWith("/api/live/agent/worlds/world/conversations/"+thread+"/turns/"+turn+"/undo",
    expect.objectContaining({method:"POST"}));
  expect(screen.queryByRole("button",{name:"Undo"})).toBeNull();
  expect(matching).toHaveBeenCalledTimes(kind==="passage"?2:0);
  expect(other).not.toHaveBeenCalled();
  effect=undefined;
  send("What happens next?",true);
  await screen.findByText("Reply 2");
  expect(requests).toHaveLength(2);
});

it.each(["edit","navigated","stale","wrong turn","wrong page","applied","discarded","delivered","lost","reloaded"])(
  "opens a saved Build proposal only on its exact page (%s)",async mode=>{
  vi.stubGlobal("crypto",webcrypto);
  const page=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:"<p>Before</p><p>After</p>"});
  document.body.append(page.view.dom);
  page.commands.setTextSelection(7);
  const change=vi.fn();
  const state={editor:page,worldId:"world",documentId:"bridge",revision:3,contentSha256:"a".repeat(64),
    visibility:"internal" as const,draftGeneration:0,selectionGeneration:0,canEdit:true};
  const bridge=createBuildComposeBridge(()=>state,change);
  const captured=await bridge.capture();
  const restore=vi.spyOn(bridge,"restore");
  const turn=crypto.randomUUID();
  const action=crypto.randomUUID();
  const fingerprint="f".repeat(64);
  const text="Raise a copper lamp.";
  const basis=captured.basis;
  saved.push({sequence:1,status:"completed",turn_id:turn,revision:4,idempotency_key:choiceKey,
    user_text:"Add a lamp.",assistant_text:"The suggestion is ready.",build_suggestion_id:action,
    citation_preview:null,authored_references:null,reply_object:null,provenance:{
      world_id:"world",surface_id:"build",surface_resolution:"resolved",surface_instance_id:"book",
      primary_work:{kind:"build",resolution:"resolved",object_id:"bridge",revision:"3",content_sha256:basis.content_sha256}}});
  const url="/api/live/agent/worlds/world/build-proposals/"+action;
  const normal=history.getMockImplementation()!;
  const opens:RequestInit[]=[];
  const operations:string[]=[];
  let release!:()=>void;
  const wait=new Promise<void>(resolve=>{release=resolve;});
  history.mockImplementation(async(path,init,...rest)=>{
    if(path===url+"/review"){
      const operation=JSON.parse(String(init?.body)).operation;
      operations.push(operation);
      return respond({schema:"dmb_build_proposal_review_v2",world_id:"world",action_id:action,
        reservation_sha256:fingerprint,placement_caret:basis.caret,revision:1,state:"editing",markdown:text});
    }
    if(!String(path).startsWith(url+"/suggestion?"))return normal(path,init,...rest);
    opens.push(init!);
    if (mode==="navigated") await wait;
    if (mode==="stale") return respond({},409);
    return respond({review_state:mode==="applied"||mode==="discarded"?mode:null,
      record:{schema_version:"dmb_build_document_proposal_v1",action_id:action,state:"proposed",request_fingerprint:fingerprint,
        inserted_in_draft:false,proposal:{replacement_markdown:text,assumptions:[]},reservation:{
          expected_pointer_revision:3,conversation_id:thread,idempotency_key:action,
          origin:{durable_turn_id:mode==="wrong turn"?choiceKey:turn},
          basis:mode==="wrong page"?{...basis,document_id:"another"}:basis}}});
  });
  const current=(id="bridge")=><StrictMode><WorldWorkspaceLayout route="build" pageAdmitted Conversation={RegisteredWorldConversation}>
    <SavedBuild revision={3} documentId={id} bridge={bridge}/>
  </WorldWorkspaceLayout></StrictMode>;
  const live=["delivered","lost","reloaded"].includes(mode);
  const editable=mode==="edit"||live;
  if (live) {
    saved.length=0;
    nextBuild={turn,action};
    loseTerminal=mode==="lost";
  }
  let view=render(current(live?"bridge":"another"));
  const control={name:"Review Build suggestion"};
  try{
    if (live) {
      await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
      send("Add a lamp.");
      await screen.findByRole("button",control);
      if (mode==="reloaded") {
        view.unmount();
        view=render(current("another"));
      } else view.rerender(current("another"));
    }
    await screen.findByText("The suggestion is ready.");
    expect(screen.queryByRole("button",control)).toBeNull();
    view.rerender(current());
    const button=await screen.findByRole("button",control);
    expect(opens).toHaveLength(0);
    expect(restore).not.toHaveBeenCalled();
    fireEvent.click(button);
    await waitFor(()=>expect(opens).toHaveLength(1));
    expect(history.mock.calls.map(([path])=>path)).toContain(url+"/suggestion?conversation_id="+thread+
      "&turn_id="+turn+"&revision=4&document_id=bridge&pointer_revision=3");
    if(mode==="navigated"){
      view.rerender(current("another"));
      expect(opens[0].signal?.aborted).toBe(true);
      await act(async()=>release());
      view.rerender(current());
      await screen.findByRole("button",control);
    }else if(editable){
      await screen.findByRole("textbox",{name:"Suggestion text"});
      expect(restore).toHaveBeenCalledOnce();
      fireEvent.click(screen.getByRole("button",{name:"Close suggestion review"}));
      await waitFor(()=>expect(screen.queryByRole("textbox",{name:"Suggestion text"})).toBeNull());
    }else if(mode==="applied"||mode==="discarded"){
      await screen.findByText(mode==="applied"?"Suggestion applied to the page.":"Suggestion discarded.");
    }else await screen.findByText("Buddy couldn’t verify this saved suggestion.");
    expect(operations).toEqual(editable?["open"]:[]);
    if (!editable) expect(restore).not.toHaveBeenCalled();
    expect(change).not.toHaveBeenCalled();
    expect(JSON.stringify(page.getJSON())).toEqual(captured.editorJson);
    send("Why a copper lamp?");
    await screen.findByText("Reply saved.");
    expect(opens).toHaveLength(1);
    expect(requests).toHaveLength(live?2:1);
  }finally{
    release();
    view.unmount();
    page.destroy();
    page.view.dom.remove();
  }
});

function SavedBuild({revision,documentId="bridge",bridge}:{revision:number;documentId?:string;bridge?:BuildComposeBridge}) {
  const worldId=scope.world;
  const source=useMemo(()=>({worldId,documentId,revision,contentSha256:"a".repeat(64),
    surfaceInstanceId:"book",title:"Private page",dirty:true}),[worldId,documentId,revision]);
  usePublishWorldBuildConversation(source,undefined,bridge);
  return null;
}

it.each(["ordinary","caret","selection","different document","different thread","wrong key","detached",
  "boundary moved","boundary typed","boundary remounted","remounted","changed editor","changed selection","changed during capture","locked","wrong basis","throws"])(
  "keeps Build placement private until an exact request (%s)",async mode=>{
  vi.stubGlobal("crypto",webcrypto);
  const savedMarkdown="# Major beats\n\n\nPrivate copper lamp.\n";
  const page=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:markdownToTiptapDoc(savedMarkdown).doc});
  const contentSha256=Buffer.from(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(savedMarkdown))).toString("hex");
  page.commands.setTextSelection(mode==="selection"?{from:14,to:21}:1);
  const worldId=scope.world;
  const documentId="gate";
  const source={worldId,documentId,revision:3,contentSha256,
    surfaceInstanceId:"book",title:"Gate",dirty:!mode.startsWith("boundary")};
  const state={...source,savedMarkdown,editor:page,visibility:"internal" as const,
    draftGeneration:2,selectionGeneration:4,canEdit:mode!=="locked"};
  const bridge=createBuildComposeBridge(()=>state,()=>{});
  const original=bridge.capture;
  const capture=vi.spyOn(bridge,"capture").mockImplementation(async(target)=>{
    if(mode==="throws")throw new Error("private capture error");
    const current=await original(target);
    if(mode==="changed during capture")page.commands.setTextSelection(2);
    if(mode==="wrong basis")current.basis.registry_revision++;
    return current;
  });
  function Page(){
    const target=useWorkingTarget({surface:"build",worldId,localId:"book",generation:2,editable:state.canEdit,
      editor:page,title:"Gate",populated:true,documentId,revision:3,dirty:source.dirty});
    usePublishWorldBuildConversation(source,undefined,bridge,target);
    return null;
  }
  const host=(key=1)=><StrictMode><WorldWorkspaceLayout route="build" pageAdmitted Conversation={RegisteredWorldConversation}>
    <Page key={key}/>
  </WorldWorkspaceLayout></StrictMode>;
  let ask!:()=>void,finish!:()=>void;
  if(mode!=="ordinary"){
    requestDraft=new Promise(resolve=>{ask=resolve;});
    const hold=new Promise<void>(resolve=>{finish=resolve;});
    requestReceipt=()=>hold;
    requestAuthoring={purpose:"build_authoring",target:{...(mode.startsWith("boundary") && {saved_boundary:true}),document_id:mode==="different document"?"other":documentId,
      content_sha256:source.contentSha256,revision:3,conversation_id:mode==="different thread"?choiceKey:thread,
      pointer_revision:3},...(mode==="wrong key" && {idempotency_key:crypto.randomUUID()})};
  }
  const view=render(host());
  try{
    send("Could the gate be alive?",true);
    await waitFor(()=>expect(requests).toHaveLength(1));
    expect(capture).not.toHaveBeenCalled();
    expect(JSON.stringify(requests[0])).not.toContain("Private copper lamp");
    if (mode==="selection") expect(requests[0].origin_work).toMatchObject({text_selection:true});
    else expect(requests[0].origin_work).not.toHaveProperty("text_selection");
    expect(requests[0].primary_work).toBeNull();
    if(mode!=="ordinary"){
      if(mode==="detached")view.rerender(shell("plan"));
      if(mode==="remounted" || mode==="boundary remounted")view.rerender(host(2));
      if(mode==="boundary moved")act(()=>{page.commands.setTextSelection({from:2,to:5});});
      if(mode==="changed editor" || mode==="boundary typed")act(()=>{page.commands.insertContent("Later ");});
      if(mode==="changed selection")act(()=>{page.commands.setTextSelection(3);});
      await act(async()=>ask());
      await waitFor(()=>expect(receipts).toHaveLength(1));
      expect(receipts[0]).toMatchObject({purpose:"build_authoring",draft:null,
        build:mode==="selection"||mode==="caret"||mode==="boundary moved"?{
          idempotency_key:await worldTurnIdempotencyKey(worldId,requests[0].turn_id),
          expected_pointer_revision:3,conversation_id:thread,draft_markdown:mode==="boundary moved"?savedMarkdown:expect.stringContaining("Private copper lamp."),
          basis:{world_id:worldId,document_id:documentId,registry_revision:3,caret:mode==="boundary moved"?2:mode==="selection"?14:1,
            ...(mode==="selection" && {selection:{end:21,text:"Private"}})},
        }:null});
      if(mode==="selection" || mode==="boundary moved")expect(receipts[0]).not.toHaveProperty("build.boundary_editor_json");
      if(mode==="boundary moved"){
        expect(receipts[0]).toHaveProperty("build.basis.draft_sha256",contentSha256);
        expect(receipts[0]).not.toHaveProperty("build.basis.selection");
      }
      if(mode==="caret")expect(receipts[0]).toHaveProperty("build.boundary_editor_json",JSON.stringify(page.getJSON()));
      await act(async()=>finish());
    }
    await screen.findByText("Reply 1");
    requestReceipt=requestDraft=requestAuthoring=undefined;
    send("Could it bargain?");
    await screen.findByText("Reply 2");
    expect(capture).toHaveBeenCalledTimes(["caret","selection","boundary moved","changed during capture","wrong basis","throws"].includes(mode)?1:0);
    expect(JSON.stringify(requests[1])).not.toContain("Private copper lamp");
  }finally{
    finish?.();
    view.unmount();
    page.destroy();
  }
});

function SavedRun() {
  usePublishWorldPlayConversation({worldId:scope.world,runId:"journey",runRevision:6,playField:{field:"scene_note",review_revision:0},beatId:"beat:dawn",
    sceneId:"scene:one",inspectedSceneId:"scene:two",surfaceInstanceId:"private-run",
    contentBasis:{edition_revision:0,edition_revision_id:null,content_sha256:"c".repeat(64)}});
  return null;
}

it("offers a saved scene for preparation only with a settled card and keeps dirty Send available",async()=>{
  const view=render(savedView("plan",3,false,true));
  send("How could the fight unfold?");
  await screen.findByText("Reply 1");
  expect(requests[0].origin_work).toMatchObject({scene_saved:true,playable_target:{id:"scene:bell"}});
  view.rerender(savedView("plan"));
  send("What would change at night?",true);
  await screen.findByText("Reply 2");
  expect(requests[1].origin_work).not.toHaveProperty("scene_saved");
  expect(textBetween).not.toHaveBeenCalled();
});

it.each(["text","composed","visible scene","wrong scene","selected words","retired scene","lost selection","ordinary","locked","unmounted","remounted","edited","moved","saving","changed during capture",
  "different revision","different thread","different pointer","different key","unavailable"])(
  "requests Adventure placement only for this original editor and turn (%s)",async mode=>{
    vi.stubGlobal("crypto",webcrypto);
    let ask!:()=>void, finish!:()=>void;
    const documentId=crypto.randomUUID();
    const world=scope.world;
    const digest="f".repeat(64);
    if (mode!=="ordinary") {
      requestDraft=new Promise(resolve=>{ask=resolve;});
      const held=new Promise<void>(resolve=>{finish=resolve;});
      requestReceipt=()=>held;
      requestAuthoring={purpose:"plan_authoring",target:{document_id:documentId,content_sha256:digest,
        revision:mode==="different revision"?8:7,conversation_id:mode==="different thread"?choiceKey:thread,
        pointer_revision:mode==="different pointer"?4:3},
        ...(mode==="different key" && {idempotency_key:crypto.randomUUID()})};
    }
    const retired=mode==="retired scene";
    const selected=retired || mode==="selected words" || mode==="lost selection";
    const card=selected || mode==="visible scene" || mode==="wrong scene";
    const sourceMarkdown=card ? "<!-- dmb-playable-element:v1 kind=scene id=scene:arrival -->\n## Arrival\n\nOriginal.\n"
      : "Original.\n\nSecond.\n";
    const doc=markdownToTiptapDoc(sourceMarkdown).doc;
    const layout=mode==="composed" ? projectPresentation({type:"doc",content:[
      {type:"pageRow",attrs:{id:"row-a",min_height:0,line_mode:"guide"},content:[
        {type:"pageSlot",attrs:{id:"left",width:6},content:doc.content?.slice(0,1)},
        {type:"pageSlot",attrs:{id:"right",width:6},content:doc.content?.slice(1)}]}]},sourceMarkdown,doc).presentation! : null;
    const editor=new Editor({extensions:layout?[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS]
      :DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:layout?hydratePresentation(sourceMarkdown,layout):doc});
    if(selected && mode!=="lost selection") {
      editor.state.doc.descendants((node,pos)=>{
        if (node.isText && node.text==="Original.") editor.commands.setTextSelection({from:pos,to:pos+8});
      });
    }
    const state={editor,worldId:world,documentId,baseRevision:7,baseContentSha256:digest,sourceMarkdown,
      draftGeneration:2,selectionGeneration:3,canEdit:true,
      ...(card && {currentSceneTarget:{kind:"scene" as const,id:"scene:arrival"}}),
      ...(layout && {composedAuthoring:{saved:layout,draft:layout}})};
    let generation=2;
    const bridge:WorldPlanEditBridge={
      canCaptureAuthoring:vi.fn(()=>mode!=="locked"),
      freezeComposedAuthoring:vi.fn(async()=>layout ? freezeComposedPlanAuthoring(state,()=>state) : null),
      captureAuthoring:vi.fn(async identity=>{
        if (mode==="unavailable") throw new Error("unavailable");
        return captureWorldPlanAuthoringTarget(state,()=>state,identity);
      }),
      capturePlacementCatalog:vi.fn(async(target,capture)=>{
        const catalog=await capturePlanPlacementCatalog(target.editor,capture,true);
        if(mode==="changed during capture") generation++;
        return catalog;
      }),
      capture:vi.fn(),apply:vi.fn(),restoreSelection:vi.fn(),
    };
    const page=(changed=false)=><StrictMode>
      <WorldWorkspaceLayout route="plan" pageAdmitted Conversation={RegisteredWorldConversation}>
        <WorldPlanConversationRegistration key={changed && mode==="remounted"?"new":"original"}
          worldId={world} worldName="Test World" documentId={documentId} revision={7} surfaceInstanceId="private"
          snapshotPin={{worldId:world,documentId,objectRevision:7,workRevisionId:choiceKey,revisionN:4,contentSha256:digest}}
          currentGeneration={()=>generation} editBridge={bridge} selectionGeneration={changed && mode==="moved"?4:3}
          draftGeneration={2} pageReady savedDirty={!card} editorSelectionActive={selected} saveInFlight={changed && mode==="saving"}
          {...(retired && {playableTarget:{kind:"scene" as const,id:"scene:old"},playableTargetStale:true,
            playableTargetBasis:{revision:6,contentSha256:"c".repeat(64)}})}
          displayedSavedScene={card && !retired ? mode==="wrong scene"?"scene:next":"scene:arrival" : undefined}/>
      </WorldWorkspaceLayout></StrictMode>;
    try {
      const view=render(page());
      send(mode==="ordinary"?"What could happen?":"Suggest an addition.",true);
      await waitFor(()=>expect(requests).toHaveLength(1));
      expect(JSON.stringify(requests)).not.toContain("Original.");
      expect(bridge.canCaptureAuthoring).not.toHaveBeenCalled();
      if (retired) {
        expect(requests[0].origin_work).toMatchObject({text_selection:true,work:{expected_revision:7}});
        expect(requests[0].origin_work).not.toHaveProperty("playable_target");
        expect(requests[0].origin_work).not.toHaveProperty("scene_saved");
      } else if (selected) expect(requests[0].origin_work).toMatchObject({text_selection:true,scene_saved:true,
        playable_target:{id:"scene:arrival"}});
      if(mode!=="ordinary") {
        if (mode==="edited") generation++;
        if (mode==="unmounted") view.rerender(shell("build"));
        if (mode==="moved" || mode==="remounted" || mode==="saving") view.rerender(page(true));
        await act(async()=>ask());
        await waitFor(()=>expect(receipts).toHaveLength(1));
        expect(receipts[0]).toMatchObject({purpose:"plan_authoring",draft:null,
          authoring:mode==="text"||mode==="composed"||mode==="visible scene"||mode==="selected words"||retired?{
            capture:{world_id:world,document_id:documentId,conversation_id:thread,expected_pointer_revision:3,
              draft_generation:2,selection_generation:3,draft_markdown:sourceMarkdown,
              ...(selected ? {target_kind:"replace_selection",selected_text:"Original"} :
                card && {target_kind:"replace_playable_body",playable_target:{id:"scene:arrival"}}),
              idempotency_key:await worldTurnIdempotencyKey(world,requests[0].turn_id)},
            catalog:layout?null:{schema:"dmb_plan_placement_catalog_v2"}}:null});
        await act(async()=>finish());
      }
      await screen.findByText("Reply 1");
      requestReceipt=requestDraft=requestAuthoring=undefined;
      send("One more idea?");
      await screen.findByText("Reply 2");
      expect(bridge.captureAuthoring).toHaveBeenCalledTimes(
        ["text","visible scene","wrong scene","selected words","retired scene","lost selection","unavailable","changed during capture"].includes(mode)?1:0);
      expect(bridge.freezeComposedAuthoring).toHaveBeenCalledTimes(
        ["text","visible scene","wrong scene","selected words","retired scene","lost selection","composed","unavailable","changed during capture"].includes(mode)?1:0);
      expect(bridge.apply).not.toHaveBeenCalled();
      expect(JSON.stringify([requests,sessionStorage,localStorage])).not.toContain("Original.");
    } finally {editor.destroy();}
  });

it.each(["saved","editing","navigated","away and back","remounted","ordinary"])("binds a pending save only on demand (%s)",async mode=>{
  let ask!:()=>void, finish!:()=>void;
  if(mode!=="ordinary") {
    requestDraft=new Promise(resolve=>{ask=resolve;});
    const held=new Promise<void>(resolve=>{finish=resolve;});
    requestReceipt=()=>held;
  }
  const card=(ready=false,edit=5,scene="scene:gate")=>
    <StrictMode><WorldWorkspaceLayout route="plan" pageAdmitted Conversation={RegisteredWorldConversation}>
      <WorldPlanConversationRegistration key={ready && mode==="remounted"?"replacement":"original"}
        worldId={scope.world} worldName="Test World" visibleScene={scene}
        currentGeneration={()=>edit} documentId={thread} revision={ready?4:3} surfaceInstanceId="private"
        snapshotPin={ready||mode==="ordinary"?{worldId:scope.world,documentId:thread,objectRevision:ready?4:3,
          workRevisionId:"811dca41-e054-4265-af4d-a95842d24f16",revisionN:2,contentSha256:"b".repeat(64)}:undefined}
        displayedSavedScene={ready?scene:undefined} editBridge={null} selectionGeneration={0}
        draftGeneration={edit} pageReady savedDirty={!ready} saveInFlight={!ready}/>
    </WorldWorkspaceLayout></StrictMode>;
  const view=render(card());
  send(mode==="ordinary"?"Give me two ideas.":"Prepare the combat.",true);
  await waitFor(()=>expect(requests).toHaveLength(1));
  const target={document_id:thread,scene_id:"scene:gate",generation:5};
  expect(requests[0].pending_scene).toEqual(target);
  if(mode==="ordinary")expect(requests[0].origin_work?.work.object_id).toBe(thread);
  else expect(requests[0].origin_work).toBeUndefined();
  expect(receipts).toHaveLength(0);
  if(mode!=="ordinary"){
    await act(async()=>ask());
    if(mode==="away and back")view.rerender(shell("build"));
    view.rerender(card(true,mode==="editing"?6:5,mode==="navigated"?"scene:elsewhere":"scene:gate"));
    await waitFor(()=>expect(receipts).toHaveLength(1));
    expect(receipts[0]).toMatchObject({draft:null,saved_scene:mode==="saved"?{
      target,revision:4,revision_n:2,content_sha256:"b".repeat(64),work_revision_id:"811dca41-e054-4265-af4d-a95842d24f16"}:null});
    await act(async()=>finish());
  }
  await screen.findByText("Reply 1");
  expect(textBetween).not.toHaveBeenCalled();
  requestReceipt=requestDraft=undefined;
  send("Another idea?");
  await screen.findByText("Reply 2");
});

it("uses the visible saved card after autosave retires a selection without changing earlier sends", async()=>{
  const view=render(savedView("plan",3,false,true));
  send("Tell me about the bell.");
  await screen.findByText("Reply 1");
  view.rerender(savedView("plan",5,true,true,"scene:arrival"));
  send("What is on the current card?",true);
  await screen.findByText("Reply 2");
  expect(requests[0].origin_work).toMatchObject({work:{expected_revision:3},playable_target:{id:"scene:bell"}});
  expect(requests[1].origin_work).toMatchObject({scene_saved:true,work:{expected_revision:5},
    playable_target:{id:"scene:arrival"}});
  expect(textBetween).not.toHaveBeenCalled();
});

function savedView(route:"build"|"plan"|"play",revision=3,stale=false,clean=false,displayedSavedScene?:string,link?:React.ReactNode) {
  const pin={worldId:scope.world,documentId:"crossing",objectRevision:revision,workRevisionId:"edition",
    revisionN:4,contentSha256:"b".repeat(64)};
  return <StrictMode><WorldWorkspaceLayout route={route} pageAdmitted Conversation={RegisteredWorldConversation}>
    {link}
    {route==="build" ? <SavedBuild revision={revision}/> : route==="play" ? <SavedRun/> :
      <WorldPlanConversationRegistration worldId={scope.world} worldName="Test World"
        documentId="crossing" revision={revision} snapshotPin={pin} surfaceInstanceId="private-plan"
        playableTarget={{kind:"scene",id:"scene:bell"}} playableTargetStale={stale} displayedSavedScene={displayedSavedScene}
        playableTargetBasis={{revision,contentSha256:pin.contentSha256}}
        editBridge={null} draftGeneration={1} selectionGeneration={0}
        savedDirty={!clean} pageReady={clean} saveInFlight={!clean}/>}
  </WorldWorkspaceLayout></StrictMode>;
}

it("requires a fresh workspace registration after an account switch in the same World",async()=>{
  const host=(key:string,documentId="bridge")=><WorldRegistrationProvider worldId={scope.world}>
    <SavedBuild key={key} revision={3} documentId={documentId}/>
    <RegisteredWorldConversation worldId={scope.world} surface="build"/>
  </WorldRegistrationProvider>;
  const view=render(host("first"));
  scope.subject="next-gm";
  view.rerender(host("first","other-page"));
  send("Where could we go?");
  await screen.findByText("Reply 1");
  expect(requests[0].origin_work).toBeUndefined();
  scope.subject="gm";
  saved.length=0;
  view.rerender(host("first","other-page"));
  send("Which way?");
  await screen.findByText("Reply 2");
  expect(requests[1].origin_work).toBeUndefined();
  view.rerender(host("second"));
  send("What is here?");
  await screen.findByText("Reply 3");
  expect(requests[2].origin_work?.work.object_id).toBe("bridge");
});

it.each(["bad\u0000id","bad\ud800id"])("omits malformed saved IDs without losing Send (%#)",async documentId=>{
  render(<WorldRegistrationProvider worldId={scope.world}>
    <SavedBuild revision={3} documentId={documentId}/>
    <RegisteredWorldConversation worldId={scope.world} surface="build"/>
  </WorldRegistrationProvider>);
  send("Make up a traveler.");
  await screen.findByText("Reply 1");
  expect(requests[0].origin_work).toBeUndefined();
});

it("pins saved origins at Send across queued workspace and revision changes without reading content",async()=>{
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  const view=render(savedView("build"));
  send("A house crosses the marsh.");
  await screen.findByText("Reply 1");
  const recovery=Object.keys(localStorage).find(k=>k.startsWith("buddy.discussion.v1:"))!;
  expect(JSON.parse(localStorage.getItem(recovery)!).origin).toEqual({surface:"build",instance:requests[0].surface.instance_id});
  view.rerender(savedView("plan",8));
  send("It walks on stilts.",true);
  view.rerender(savedView("play"));
  send("Who is watching from here?");
  view.rerender(savedView("build",7));
  send("Bring them home.");
  expect(requests).toHaveLength(1);
  await act(async()=>release());
  await screen.findByText("Reply 4");
  const build={kind:"build",object_id:"bridge",expected_revision:3,expected_content_sha256:"a".repeat(64)};
  expect(requests.map(r=>r.origin_work)).toEqual([
    {work:build},
    {work:{kind:"plan",object_id:"crossing",expected_revision:8,expected_revision_n:4,expected_content_sha256:"b".repeat(64)},
      playable_target:{schema:"dmb_plan_playable_target_v1",kind:"scene",id:"scene:bell"}},
    {work:{kind:"run",object_id:"journey",expected_revision:6,
      play_content_basis:{edition_revision:0,edition_revision_id:null,content_sha256:"c".repeat(64)}},
      play_field:{field:"scene_note",review_revision:0},
      play_target:{beat_id:"beat:dawn",scene_id:"scene:one",inspected_scene_id:"scene:two",marker_grammar_version:"v2"}},
    {work:{...build,expected_revision:7}},
  ]);
  expect(requests.every(r=>r.primary_work===null && r.client_work_state==="none")).toBe(true);
  expect(JSON.stringify(requests)).not.toContain("Private page");
  expect(textBetween).not.toHaveBeenCalled();
});

it("keeps talking without an invalid saved basis or a stale card",async()=>{
  const view=render(savedView("plan",3,true));
  send("Imagine a festival.");
  await screen.findByText("Reply 1");
  view.rerender(savedView("build",0));
  send("What happens next?");
  await screen.findByText("Reply 2");
  expect(requests.map(r=>r.origin_work)).toEqual([undefined,undefined]);
});

it("uses one World owner across Build, pending navigation, locked Prep, Run and reload",async()=>{
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  const view=render(shell("build"));
  send("A walking house crosses the marsh.");
  await screen.findByText("Reply 1");
  view.rerender(shell("plan",false));
  expect(screen.getByText("Reply 1")).toBeVisible();
  view.rerender(shell("plan",true,false));
  send("Correction. It floats.",true);
  expect(requests).toHaveLength(1);
  await act(async()=>release());
  await screen.findByText("Reply 2");
  view.rerender(shell("play"));
  send("What can the party try?");
  await screen.findByText("Reply 3");
  view.rerender(shell("build"));
  send("Keep the second option.",true);
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(4));
  expect(history.mock.calls.length).toBeLessThanOrEqual(2);
  expect(requests.map(r=>r.surface.surface_id)).toEqual(["build","plan","play","build"]);
  expect(new Set(requests.map(r=>r.turn_id)).size).toBe(4);
  expect(requests.every(r=>r.conversation_baseline.expected_active_conversation_id===thread && r.primary_work===null)).toBe(true);
  expect(JSON.stringify(requests)).not.toMatch(/private-|Private editor text/);
  expect(textBetween).not.toHaveBeenCalled();
  view.unmount();
  render(shell("play"));
  await screen.findByText("Reply 4");
  expect(screen.getAllByRole("listitem")).toHaveLength(4);
  expect(requests).toHaveLength(4);
});

it.each(["build","plan"] as const)("only sends a %s editor excerpt after the stream requests it",async route=>{
  let release!:()=>void;
  requestDraft=new Promise(resolve=>{release=resolve;});
  render(shell(route));
  send("What happens in this paragraph?");
  await waitFor(()=>expect(requests).toHaveLength(1));
  expect(textBetween).not.toHaveBeenCalled();
  expect(JSON.stringify(requests)).not.toContain("Private editor text");
  await act(async()=>release());
  await screen.findByText("Reply saved.");
  expect(drafts).toEqual([{title:"Secret",text:"Private editor text",selection:"Private editor text",truncated:false}]);
});

it.each(["retired","throws","locked"])("delivers the answer when a requested editor is %s",async mode=>{
  let release!:()=>void;
  requestDraft=new Promise(resolve=>{release=resolve;});
  if (mode==="throws") textBetween.mockImplementationOnce(()=>{throw new Error("missing editor");});
  const view=render(shell("plan",true,mode!=="locked"));
  send("Read this paragraph.");
  await waitFor(()=>expect(requests).toHaveLength(1));
  if (mode==="retired") view.rerender(shell("build"));
  await act(async()=>release());
  await screen.findByText("Reply saved.");
  expect(drafts).toEqual([null]);
  if (mode!=="throws") expect(textBetween).not.toHaveBeenCalled();
  requestDraft=undefined;
  send("Another option?",true);
  await screen.findByText("Reply 2");
  expect(drafts).toHaveLength(1);
});

it.each(["world","subject"] as const)("retires active and queued messages when the %s changes",async field=>{
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  const view=render(shell("build"));
  send("Keep this private.");
  await screen.findByText("Reply 1");
  send("An earlier follow-up.",true);
  scope[field]="other";
  view.rerender(shell("plan"));
  await act(async()=>release());
  expect(requests).toHaveLength(1);
  expect(screen.queryByText("Keep this private.")).toBeNull();
  expect(screen.queryByText("An earlier follow-up.")).toBeNull();
  expect(screen.queryByText("Reply 1")).toBeNull();
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBeEnabled();
});

it("keeps conversation available without an admitted page and uses no editor",async()=>{
  const view=render(shell("play",false));
  send("What could the players try?",true);
  await screen.findByText("Reply saved.");
  expect(requests[0].surface.surface_id).toBe("workspace");
  view.rerender(shell("plan",true,false));
  send("What might go wrong?");
  await screen.findByText("Reply 2");
  expect(requests[1].conversation_baseline.observed_reply_id).toBe(saved[0].turn_id);
  expect(textBetween).not.toHaveBeenCalled();
});

it.each([true,false])("starts a fresh thread from the layout with a fourth registration %s",async registered=>{
  render(registered ? fourth() : shell("plan",false));
  send("Previous idea.",registered);
  await screen.findByText("Reply saved.");
  fireEvent.click(screen.getByRole("button",{name:"New conversation"}));
  await waitFor(()=>expect(screen.queryByText("Previous idea.")).toBeNull());
  send("A lighthouse disappears.",!registered);
  await screen.findByText("Reply 2");
  expect(postWorldAgentNewConversation).toHaveBeenCalledOnce();
  const created=await vi.mocked(postWorldAgentNewConversation).mock.results[0].value;
  expect(requests[1].conversation_baseline).toMatchObject({expected_active_conversation_id:created.conversation_id,
    expected_pointer_revision:4,observed_reply_id:null});
});

it.each([true,false,"atlas"] as const)("recovers one dropped stream and takes the next question with page admission %s",async admitted=>{
  loseTerminal=true;
  const view=render(admitted==="atlas"?fourth():shell("plan",admitted,false));
  send("A door swings open.",!admitted);
  await screen.findByText("Reply saved.");
  expect(getWorldTurnOutcome).toHaveBeenCalledExactlyOnceWith("world",requests[0].turn_id,thread,expect.anything());
  expect(screen.getAllByText("Reply 1")).toHaveLength(1);
  view.rerender(shell("play"));
  send("What could be behind it?",!!admitted);
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests).toHaveLength(2);
  expect(requests[1].conversation_baseline.observed_reply_id).toBe(saved[0].turn_id);
  expect(textBetween).not.toHaveBeenCalled();
});

it.each(["build","plan","play"] as const)("keeps typing through %s admission without replacing the destination draft",async route=>{
  const view=render(shell(route));
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input(),{target:{value:"Saved unsent thought."}});
  view.rerender(shell(route,false));
  expect(input()).toHaveValue("");
  fireEvent.change(input(),{target:{value:"While loading."}});
  view.rerender(shell(route));
  expect(input()).toHaveValue("While loading.");
  fireEvent.keyDown(input(),{key:"Enter"});
  await screen.findByText("Reply saved.");
  expect(input()).toHaveValue("Saved unsent thought.");
  expect(requests.map(r=>[r.message,r.surface.surface_id])).toEqual([["While loading.",route]]);
  view.rerender(shell("plan",false));
  expect(input()).toHaveValue("");
});

it.each(["idle","loading"] as const)("keeps a message typed over the Build opening (%s) separate from the starter",async status=>{
  const {BuildEmptyLanding}=await import("../buildSurface/BuildSurfaceShell");
  const host=(page:"saved"|"empty"|"pending")=><StrictMode>
    <WorldWorkspaceLayout route="build" pageAdmitted Conversation={RegisteredWorldConversation}>
      {page!=="saved" ? <BuildEmptyLanding authenticated loadStatus={page==="empty"?"empty":status} saving={false}
        worldId={scope.world} draftScope="test" actionsHost={null}/> : <SavedBuild revision={1}/>}
    </WorldWorkspaceLayout>
  </StrictMode>;
  const view=render(host("empty"));
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input(),{target:{value:"Unsent starter text"}});
  view.rerender(host("pending"));
  expect(input()).toHaveValue("");
  fireEvent.change(input(),{target:{value:"Riverglass"}});
  expect(input()).toHaveValue("Riverglass");
  view.rerender(host("saved"));
  expect(input()).toHaveValue("Riverglass");
  expect(requests).toHaveLength(0);
  view.rerender(host("empty"));
  expect(input()).toHaveValue("Unsent starter text");
});

it("does not move pending Build typing to an unrelated Prep admission",()=>{
  const view=render(shell("build",false));
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input(),{target:{value:"Build thought."}});
  view.rerender(shell("plan",false));
  expect(input()).toHaveValue("");
  view.rerender(shell("build"));
  expect(input()).toHaveValue("Build thought.");
});

vi.mock("../buildSurface/BuildSurfacePage",()=>({
  BuildSurfacePage:()=> {
    const {setPaneOpen}=useAgentInteraction();
    return <DocumentConversationDock contextLabel="Build" surface="build" reader={<>
      <div>App Build page</div>
      <button onClick={()=>setPaneOpen(true)}>Ask about this page</button>
    </>}>{()=> <SavedBuild revision={3} documentId="bridge"/>}</DocumentConversationDock>;
  },
}));

const managedWorld={schema_version:"dmb_world_container_record_v1",world_id:"world",name:"Test World",
  source_root_relpath:"world",created_at:"2026-12-19T00:00:00Z",
  native_graph_binding:{status:"inactive",binding_version:1}} as const;
function app(locationSnapshot:string) {
  scope.routing=true;
  return <StrictMode><SelectedWorldProvider locationSnapshot={locationSnapshot}>
    <BuddyApp locationSnapshot={locationSnapshot}/>
  </SelectedWorldProvider></StrictMode>;
}

it("dismisses a pending library on collapse and leaves Escape to the fullscreen library dialog",async({onTestFinished})=>{
  worldAccess(false);
  const prototype=HTMLDialogElement.prototype;
  const previous=Object.getOwnPropertyDescriptor(prototype,"showModal");
  Object.defineProperty(prototype,"showModal",{configurable:true,value(this:HTMLDialogElement){this.open=true;}});
  onTestFinished(()=>{
    if (previous) Object.defineProperty(prototype,"showModal",previous);
    else Reflect.deleteProperty(prototype,"showModal");
    libraryLoad=undefined;
  });
  let finish!:()=>void;
  libraryLoad=new Promise(resolve=>{finish=resolve;});
  render(app("/build?world=world"));
  await screen.findByText("App Build page");
  openDock();
  const button=(name:string)=>screen.getByRole("button",{name});
  fireEvent.click(button("Saved conversations"));
  expect(screen.getByText("Loading conversations…")).toBeInTheDocument();
  fireEvent.click(button("Close conversation"));
  await act(async()=>{finish();await import("./ConversationLibrary");});
  expect(screen.queryByRole("dialog",{name:"Conversations"})).toBeNull();
  openDock();
  expect(screen.queryByRole("dialog",{name:"Conversations"})).toBeNull();
  fireEvent.click(button("Expand conversation fullscreen"));
  fireEvent.click(button("Saved conversations"));
  const list=await screen.findByRole("dialog",{name:"Conversations"});
  expect(fireEvent.keyDown(list,{key:"Escape"})).toBe(true);
  fireEvent(list,new Event("cancel",{cancelable:true}));
  expect(screen.queryByRole("dialog",{name:"Conversations"})).toBeNull();
  expect(screen.getByRole("dialog",{name:"Conversation"})).toBeInTheDocument();
  fireEvent.keyDown(screen.getByRole("textbox",{name:"Message DungeonBuddy"}),{key:"Escape"});
  expect(screen.queryByRole("dialog")).toBeNull();
  send("Keep going.");
  await screen.findByText("Reply saved.");
});

function FirstSavePage({surface,savedPage,bind}:{surface:"build"|"plan";savedPage:boolean;bind:(move:(a:string,b:string)=>void)=>void}){
  const move=useBindComposerDraft(scope.world);
  return <>
    <button onClick={()=>bind(move)}>Store the handoff</button>
    <button onClick={()=>move(surface+":starter",surface+":bridge")}>Confirm first save</button>
    {surface==="build" ? savedPage ? <SavedBuild revision={1}/> : <NewBuildPage/>
      : <WorldPlanConversationRegistration worldId={scope.world} worldName="Test World"
          documentId={savedPage?"bridge":null} revision={savedPage?1:null} surfaceInstanceId="plan-1"
          localPlanDraftKey="starter" editBridge={null} draftGeneration={1} selectionGeneration={0}
          savedDirty={!savedPage} pageReady saveInFlight={false}/>}
  </>;
}

function NewBuildPage(){
  usePublishWorldBuildConversation(null,undefined,null,undefined,"starter");
  return null;
}

it.each(["plan","build"] as const)("keeps the selected question and the destination draft on first save in %s",async surface=>{
  worldAccess(false);
  scope.routing=true;
  let retained!:(a:string,b:string)=>void;
  const host=(savedPage:boolean)=><SelectedWorldProvider locationSnapshot="/build?world=world">
    <WorldConversationHost route={surface} pageAdmitted>
      <ConversationComposerDraftProvider>
        <FirstSavePage surface={surface} savedPage={savedPage} bind={move=>retained=move}/>
      </ConversationComposerDraftProvider>
    </WorldConversationHost>
  </SelectedWorldProvider>;
  const view=render(host(true));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input(),{target:{value:"Existing thought"}});
  view.rerender(host(false));
  expect(input()).toHaveValue("");
  await chooseGate();
  fireEvent.change(input(),{target:{value:"New question"}});
  fireEvent.click(screen.getByText("Store the handoff"));
  act(()=>{
    retained(surface+":starter",surface+":between");
    retained(surface+":between",surface+":bridge");
  });
  view.rerender(host(true));
  expect(input()).toHaveValue("New question");
  expect(requests).toHaveLength(0);
  view.unmount();
  const restored=render(host(true));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  await screen.findByRole("button",{name:"Remove reference Gate"});
  expect(input()).toHaveValue("New question");
  fireEvent.keyDown(input(),{key:"Enter"});
  await screen.findByText("Reply 1");
  expect(requests[0].authored_references?.references).toMatchObject([{node_id:"gate"}]);
  expect(input()).toHaveValue("Existing thought");
  expect(screen.queryByRole("button",{name:"Remove reference Gate"})).toBeNull();
  restored.rerender(host(false));
  expect(input()).toHaveValue("");
  fireEvent.change(input(),{target:{value:"Another question"}});
  act(()=>retained(surface+":starter",surface+":bridge"));
  expect(input()).toHaveValue("Another question");
  scope.subject="other";
  restored.rerender(host(true));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  expect(await screen.findByRole("textbox",{name:"Message DungeonBuddy"})).toHaveValue("");
});

it.each(["saved","staged","cleared destination"])("moves a draft during a pending selection on first save (%s)",async scenario=>{
  const stagedOnly=scenario==="staged";
  const delayed=scenario==="cleared destination";
  let retained!:(a:string,b:string)=>void;
  worldAccess(false);
  scope.routing=true;
  const create=vi.mocked(postWorldAgentNewConversation);
  const confirm=create.getMockImplementation()!;
  let accept!:()=>void;
  const pause=new Promise<void>(resolve=>{accept=resolve;});
  create.mockImplementationOnce(async(...args)=>{await pause;return confirm(...args);});
  const host=(savedPage:boolean)=><SelectedWorldProvider locationSnapshot="/build?world=world">
    <WorldConversationHost route="build" pageAdmitted>
      <ConversationComposerDraftProvider>
        <FirstSavePage surface="build" savedPage={savedPage} bind={move=>retained=move}/>
      </ConversationComposerDraftProvider>
    </WorldConversationHost>
  </SelectedWorldProvider>;
  const view=render(host(false));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  const button=await screen.findByRole("button",{name:"New conversation"});
  await waitFor(()=>expect(button).toBeEnabled());
  if (delayed) {
    await chooseGate();
    fireEvent.change(input(),{target:{value:"Keep for later"}});
    view.rerender(host(true));
  }
  if (!stagedOnly) fireEvent.change(input(),{target:{value:"Ask once"}});
  fireEvent.click(button);
  if (stagedOnly) fireEvent.change(input(),{target:{value:"Ask once"}});
  fireEvent.keyDown(input(),{key:"Enter"});
  if (!delayed) {
    await chooseGate();
    fireEvent.change(input(),{target:{value:"Keep for later"}});
  }
  if (stagedOnly) {
    fireEvent.click(screen.getByText("Store the handoff"));
    act(()=>{
      retained("build:starter","build:between");
      retained("build:between","build:bridge");
    });
  } else fireEvent.click(screen.getByText("Confirm first save"));
  view.rerender(host(true));
  expect(input()).toHaveValue("Keep for later");
  expect(requests).toHaveLength(0);
  await act(async()=>accept());
  await screen.findByText("Reply saved.");
  expect(requests.map(r=>r.message)).toEqual(["Ask once"]);
  expect(requests[0]).not.toHaveProperty("authored_references");
  if (delayed) expect(requests[0].origin_work).toMatchObject({work:{object_id:"bridge"}});
  else expect(requests[0]).not.toHaveProperty("origin_work");
  view.unmount();
  render(host(true));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  await screen.findByRole("button",{name:"Remove reference Gate"});
  expect(input()).toHaveValue("Keep for later");
  expect(requests).toHaveLength(1);
});

it.each(["occupied","damaged storage","closed dock","cleared while switching","reload while switching"])("offers Continue in Build once for review (%s)",async mode=>{
  worldAccess(false);
  scope.routing=true;
  const before=window.location.href;
  const adventure="/adventure?world=world&documentId=crossing";
  const build="/build?world=world&documentId=bridge";
  const storage=composerDraftStorageKey(JSON.stringify(["user:gm","world"]));
  if (mode==="damaged storage") sessionStorage.setItem(storage,"{damaged");
  const operation={phase:"complete",operation_id:"op",intent:{world_id:"world",title:"Pier",
    origin:{kind:"saved_page_excerpt",document_id:"bridge"}},page:{world_id:"world",document_id:"pier"}} as ConnectedPageOperation;
  const original="Create Pier and update the bridge.";
  vi.mocked(listWorkspaceDocuments).mockResolvedValue({records:[
    {world_id:"world",kind:"worldbuilding_source",status:"active",title:"Bridge",document_id:"bridge"},
  ]} as Awaited<ReturnType<typeof listWorkspaceDocuments>>);
  const host=(route:"build"|"plan")=><SelectedWorldProvider locationSnapshot={route==="plan"?adventure:build}>
    <WorldConversationHost route={route} pageAdmitted>
      <ConversationComposerDraftProvider>
        {route==="build" ? <SavedBuild revision={2}/> : <>
          <Document surface="plan" editable={false}/>
          <PlanConnectedPageContinuation operation={operation} worldId="world" ownerDocumentId="crossing" originalRequest={original}/>
        </>}
      </ConversationComposerDraftProvider>
    </WorldConversationHost>
  </SelectedWorldProvider>;
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  try {
    window.history.replaceState({},"",build);
    const view=render(host("build"));
    const open=await screen.findByRole("button",{name:"Open conversation"});
    if (mode!=="closed dock") fireEvent.click(open);
    if (mode==="occupied" || mode==="damaged storage" || mode==="cleared while switching") {
      await chooseGate();
      fireEvent.change(input(),{target:{value:"An earlier thought"}});
    }
    let resume:(()=>void)|undefined;
    if (mode==="cleared while switching" || mode==="reload while switching") {
      const create=vi.mocked(postWorldAgentNewConversation);
      const confirm=create.getMockImplementation()!;
      const pause=new Promise<void>(resolve=>{resume=resolve;});
      create.mockImplementationOnce(async(...args)=>{await pause;return confirm(...args);});
      const start=screen.getByRole("button",{name:"New conversation"});
      await waitFor(()=>expect(start).toBeEnabled());
      fireEvent.click(start);
      if (mode==="reload while switching") {
        fireEvent.change(input(),{target:{value:"Still choosing"}});
      } else {
        fireEvent.change(input(),{target:{value:""}});
        fireEvent.click(screen.getByRole("button",{name:"Remove reference Gate"}));
      }
    }
    for (let i=0;i<2;i++) {
      window.history.replaceState({},"",adventure);
      view.rerender(host("plan"));
      await screen.findByRole("option",{name:"Bridge"});
      fireEvent.change(screen.getByLabelText("Continue work on"),{target:{value:"bridge"}});
      fireEvent.click(screen.getByRole("button",{name:"Continue in Build"}));
      expect(window.location.pathname).toBe("/build");
      expect(new URLSearchParams(window.location.search).get("documentId")).toBe("bridge");
      view.rerender(host("build"));
      expect((await screen.findByRole<HTMLTextAreaElement>("textbox",{name:"Message DungeonBuddy"})).value).toContain(original);
      expect(screen.queryByRole("button",{name:"Remove reference Gate"})).toBeNull();
      expect(requests).toHaveLength(0);
    }
    if (mode==="reload while switching") expect(sessionStorage.getItem(storage)).not.toContain("Still choosing");
    if (resume && mode!=="reload while switching") await act(async()=>resume?.());
    expect(sessionStorage.getItem(composerDraftStorageKey("world"))).toBeNull();
    if (mode==="damaged storage") {
      expect(sessionStorage.getItem(storage)).toBe("{damaged");
      expect(screen.getByText(/Saved unsent text couldn’t be read/)).toBeVisible();
    } else {
      view.unmount();
      if (mode==="reload while switching") await act(async()=>resume?.());
      render(host("build"));
      fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
      expect((await screen.findByRole<HTMLTextAreaElement>("textbox",{name:"Message DungeonBuddy"})).value).toContain(original);
    }
    fireEvent.click(screen.getByRole("button",{name:"Send message"}));
    await screen.findByText("Reply 1");
    expect(requests).toHaveLength(1);
    expect(requests[0].message).toContain(original);
    expect(requests[0].origin_work).toMatchObject({work:{kind:"build",object_id:"bridge",expected_revision:2}});
    expect(requests[0]).not.toHaveProperty("authored_references");
    const retained=mode==="occupied" || mode==="damaged storage";
    expect(input()).toHaveValue(retained?"An earlier thought":"");
    if (retained) await screen.findByRole("button",{name:"Remove reference Gate"});
  } finally {
    window.history.replaceState({},"",before);
  }
});

function openDock() {
  fireEvent.click(screen.getByRole("button",{name:"Open conversation"}));
}

it("keeps one dock, the same form and keyboard focus through page controls, placement and collapse",async()=>{
  worldAccess(false);
  const view=render(app("/build?world=world"));
  await screen.findByText("App Build page");
  expect(view.container.querySelectorAll(".conversation-dock")).toHaveLength(1);
  const launch=screen.getByRole("button",{name:"Open conversation"});
  expect(history).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Ask about this page"}));
  const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  expect(input).toHaveFocus();
  expect(input.closest(".conversation-dock__composer")).toBeTruthy();
  await waitFor(()=>expect(history).toHaveBeenCalled());
  const reads=history.mock.calls.length;
  fireEvent.change(input,{target:{value:"Keep this thought"}});
  fireEvent.click(screen.getByLabelText("Conversation options",{selector:"summary"}));
  fireEvent.click(await screen.findByRole("button",{name:"Float"}));
  expect(input.closest(".conversation-dock")).toHaveAttribute("data-placement","float");
  fireEvent.click(screen.getByRole("button",{name:"Close conversation"}));
  expect(launch).toHaveFocus();
  expect(screen.queryByRole("textbox",{name:"Message DungeonBuddy"})).toBeNull();
  view.rerender(app("/"));
  openDock();
  expect(input).toHaveFocus();
  expect(input).toHaveValue("");
  view.rerender(app("/build?world=world"));
  await screen.findByText("App Build page");
  expect(input).toHaveValue("Keep this thought");
  expect(history).toHaveBeenCalledTimes(reads);
  expect(input.closest(".conversation-dock")).toHaveAttribute("data-placement","float");
  expect(requests).toHaveLength(0);
});

const sibling={...managedWorld,world_id:"elsewhere",name:"Elsewhere"};

it.each([false,true])("keeps the active World on bare Home and back without consulting a remembered link (local %s)",async operator=>{
  worldAccess(operator);
  const view=render(app("/build?world=world"));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  await screen.findByText("App Build page");
  const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  send("Who was there?");
  await screen.findByText("Reply 1");
  localStorage.setItem("buddy:home-continuation:gm",JSON.stringify({worldName:sibling.name,href:"/build?world=elsewhere",worldId:"elsewhere"}));
  vi.mocked(listWorldContainers).mockClear();
  view.rerender(app("/"));
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBe(input);
  send("And who stayed behind?",true);
  expect(listWorldContainers).not.toHaveBeenCalled();
  view.rerender(app("/build?world=world"));
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBe(input);
  await act(async()=>release());
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests.map(r=>[r.owner_scope.world_id,r.surface.surface_id])).toEqual([["world","build"],["world","workspace"]]);
});

it.each([false,true])("accepts messages and typing during bare Home discovery and delivers once to the only verified World (local %s)",async operator=>{
  worldAccess(operator);
  let finish!:()=>void;
  vi.mocked(listWorldContainers).mockImplementation(()=>new Promise(resolve=>{finish=()=>resolve(catalog);}));
  render(app("/"));
  expect(listWorldContainers).not.toHaveBeenCalled();
  openDock();
  send("Who did we face last session?");
  send("Was the lookout there?",true);
  fireEvent.change(screen.getByRole("textbox",{name:"Message DungeonBuddy"}),{target:{value:"Another thought"}});
  expect(history).not.toHaveBeenCalled();
  expect(requests).toHaveLength(0);
  expect(listWorldContainers).toHaveBeenCalledTimes(1);
  vi.mocked(listWorldContainers).mockClear();
  await act(async()=>finish());
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests.map(r=>r.message)).toEqual(["Who did we face last session?","Was the lookout there?"]);
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toHaveValue("Another thought");
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toHaveFocus();
  expect(screen.getAllByText("Who did we face last session?")).toHaveLength(1);
  expect(listWorldContainers).not.toHaveBeenCalled();
  expect(getHostedWorldContainer).toHaveBeenCalledTimes(operator ? 0 : 1);
});

it("keeps each original Send key through World discovery and lost confirmation",async()=>{
  worldAccess(false);
  let finish!:()=>void;
  vi.mocked(listWorldContainers).mockImplementation(()=>new Promise(resolve=>{finish=()=>resolve(catalog);}));
  render(app("/"));
  openDock();
  const generate=vi.spyOn(crypto,"randomUUID");
  let keys:string[];
  try {
    send("Keep going.");
    const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
    fireEvent.change(input,{target:{value:"Keep going."}});
    fireEvent.keyDown(input,{key:"Enter"});
    expect(input).toHaveValue("");
    expect(screen.getAllByText("Keep going.")).toHaveLength(2);
    keys=generate.mock.results.map(result=>result.value);
  } finally {generate.mockRestore();}
  expect(keys).toHaveLength(2);
  expect(new Set(keys).size).toBe(2);
  expect(requests).toHaveLength(0);
  loseTerminal=true;
  await act(async()=>finish());
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests.map(r=>r.turn_id)).toEqual(keys);
  expect(vi.mocked(getWorldTurnOutcome).mock.calls.map(([,key])=>key)).toEqual([keys[0]]);
});

it("delivers a queued question even when the dock closes before World verification",async()=>{
  worldAccess(false);
  let finish!:()=>void;
  vi.mocked(listWorldContainers).mockImplementation(()=>new Promise(resolve=>{finish=()=>resolve(catalog);}));
  render(app("/"));
  openDock();
  send("Which threats appeared?");
  fireEvent.click(screen.getByRole("button",{name:"Close conversation"}));
  await act(async()=>finish());
  await waitFor(()=>expect(requests).toHaveLength(1));
  openDock();
  await screen.findByText("Reply saved.");
  expect(requests).toHaveLength(1);
});

it("asks in conversation when two Worlds could match and rechecks the chosen World",async()=>{
  worldAccess(false);
  localStorage.setItem("buddy:home-continuation:gm",JSON.stringify({worldName:sibling.name,href:"/build?world=elsewhere",worldId:"elsewhere"}));
  vi.mocked(listWorldContainers).mockResolvedValue({...catalog,records:[sibling,managedWorld]});
  render(app("/"));
  openDock();
  send("Which threats did I actually run last session?");
  const choose=await screen.findByRole("button",{name:"Test World"});
  fireEvent(window,new Event("online"));
  expect(listWorldContainers).toHaveBeenCalledOnce();
  expect(history).not.toHaveBeenCalled();
  expect(getHostedWorldContainer).not.toHaveBeenCalled();
  expect(requests).toHaveLength(0);
  vi.mocked(getHostedWorldContainer).mockRejectedValueOnce(new Error("Revoked"));
  fireEvent.click(choose);
  await screen.findByRole("button",{name:"Check Worlds again"});
  expect(history).not.toHaveBeenCalled();
  send("What remains unused?",true);
  await screen.findByRole("button",{name:"Elsewhere"});
  expect(requests).toHaveLength(0);
  fireEvent.click(await screen.findByRole("button",{name:"Test World"}));
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests.map(r=>[r.owner_scope.world_id,r.surface.instance_id])).toEqual([["world","admission-index"],["world","admission-index"]]);
});

it("keeps World choices when the browser reconnects as they appear",async()=>{
  worldAccess(false);
  vi.mocked(listWorldContainers).mockResolvedValue({...catalog,records:[sibling,managedWorld]});
  let reconnected=false;
  function ReconnectOnChoice() {
    useLayoutEffect(()=>{
      if (reconnected || !screen.queryByRole("button",{name:"Test World"})) return;
      reconnected=true;
      window.dispatchEvent(new Event("online"));
    });
    return null;
  }
  render(<SelectedWorldProvider locationSnapshot="/">
    <ConversationWorldAccess route="index" mode="hosted">
      {(_world,access,_discovering,startDiscovery)=><>
        <button onClick={startDiscovery}>Open conversation</button>
        {access}
        <ReconnectOnChoice/>
      </>}
    </ConversationWorldAccess>
  </SelectedWorldProvider>);
  openDock();
  send("Which World was that in?");
  await screen.findByRole("button",{name:"Test World"});
  expect(reconnected).toBe(true);
  expect(listWorldContainers).toHaveBeenCalledOnce();
  expect(getHostedWorldContainer).not.toHaveBeenCalled();
});

it("retires unverified typing, questions and late lookup results on an account change",async()=>{
  worldAccess(false);
  let finish!:()=>void;
  vi.mocked(listWorldContainers).mockImplementation(()=>new Promise(resolve=>{finish=()=>resolve(catalog);}));
  const view=render(app("/"));
  openDock();
  send("Private question.");
  fireEvent.change(screen.getByRole("textbox",{name:"Message DungeonBuddy"}),{target:{value:"Private draft."}});
  scope.subject="new-gm";
  vi.mocked(listWorldContainers).mockResolvedValue({...catalog,records:[]});
  view.rerender(app("/"));
  openDock();
  await act(async()=>finish());
  expect(screen.queryByText("Private question.")).toBeNull();
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toHaveValue("");
  expect(getHostedWorldContainer).not.toHaveBeenCalled();
  expect(history).not.toHaveBeenCalled();
  expect(requests).toHaveLength(0);
});

it.each([false,true])("rechecks unavailable World access on a later Send and keeps its queue (Enter %s)",async enter=>{
  worldAccess(false);
  vi.mocked(listWorldContainers).mockRejectedValueOnce(new TypeError("offline"));
  render(app("/"));
  openDock();
  send("Keep the ferry moving.",!enter);
  await screen.findByRole("button",{name:"Check Worlds again"});
  expect(history).not.toHaveBeenCalled();
  expect(requests).toHaveLength(0);
  send("Who sees it first?",enter);
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(listWorldContainers).toHaveBeenCalledTimes(2);
  expect(getHostedWorldContainer).toHaveBeenCalledOnce();
  expect(requests.map(r=>r.message)).toEqual(["Keep the ferry moving.","Who sees it first?"]);
  expect(new Set(requests.map(r=>r.turn_id)).size).toBe(2);
  expect(requests.every(r=>r.owner_scope.world_id==="world")).toBe(true);
});

it("replaces a stalled World lookup on reconnect without accepting its late result",async()=>{
  worldAccess(false);
  let late!:()=>void;
  vi.mocked(listWorldContainers).mockImplementationOnce(()=>new Promise(resolve=>{
    late=()=>resolve({...catalog,records:[sibling]});
  }));
  render(app("/"));
  openDock();
  send("Where are we?");
  fireEvent(window,new Event("online"));
  await screen.findByText("Reply saved.");
  await act(async()=>late());
  expect(listWorldContainers).toHaveBeenCalledTimes(2);
  expect(getHostedWorldContainer).toHaveBeenCalledOnce();
  expect(requests.map(r=>r.owner_scope.world_id)).toEqual(["world"]);
});

it("rechecks an empty World list on reconnect only while a message is waiting",async()=>{
  worldAccess(false);
  vi.mocked(listWorldContainers).mockResolvedValueOnce({...catalog,records:[]})
    .mockResolvedValueOnce({...catalog,records:[]});
  render(app("/"));
  openDock();
  await screen.findByRole("button",{name:"Check Worlds again"});
  fireEvent(window,new Event("online"));
  expect(listWorldContainers).toHaveBeenCalledOnce();
  send("What does the ferryman see?");
  await screen.findByRole("button",{name:"Check Worlds again"});
  expect(requests).toHaveLength(0);
  fireEvent(window,new Event("online"));
  await screen.findByText("Reply saved.");
  expect(listWorldContainers).toHaveBeenCalledTimes(3);
  expect(getHostedWorldContainer).toHaveBeenCalledOnce();
  expect(requests.map(r=>r.message)).toEqual(["What does the ferryman see?"]);
});

it("keeps pending requests through a failed list, an empty list and a mismatched verification",async()=>{
  worldAccess(false);
  vi.mocked(listWorldContainers).mockRejectedValue(new Error("Offline"));
  render(app("/"));
  openDock();
  send("Which threats remain?");
  const retry=()=>screen.findByRole("button",{name:"Check Worlds again"});
  const first=await retry();
  vi.mocked(listWorldContainers).mockResolvedValue({...catalog,records:[]});
  fireEvent.click(first);
  await screen.findByText(/couldn’t find an available World/);
  vi.mocked(listWorldContainers).mockResolvedValue(catalog);
  vi.mocked(getHostedWorldContainer).mockResolvedValueOnce(sibling);
  fireEvent.click(await retry());
  await screen.findByText(/couldn’t verify World access/);
  expect(history).not.toHaveBeenCalled();
  expect(requests).toHaveLength(0);
  send("Include the one from the docks.",true);
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests.map(r=>r.message)).toEqual(["Which threats remain?","Include the one from the docks."]);
});

it.each([false,true])("requires a new choice if verification failed and only a different World remains (local %s)",async operator=>{
  worldAccess(operator);
  vi.mocked(listWorldContainers).mockResolvedValue({...catalog,records:[managedWorld,sibling]});
  vi.mocked(getHostedWorldContainer).mockRejectedValueOnce(new Error("Revoked"));
  render(app("/"));
  openDock();
  send("A private question for Elsewhere.");
  const elsewhere=await screen.findByRole("button",{name:"Elsewhere"});
  vi.mocked(listWorldContainers).mockClear().mockResolvedValue(catalog);
  fireEvent.click(elsewhere);
  await screen.findByRole("button",{name:"Check Worlds again"});
  fireEvent(window,new Event("online"));
  await screen.findByRole("button",{name:"Test World"});
  expect(requests).toHaveLength(0);
  expect(history).not.toHaveBeenCalled();
  expect(getHostedWorldContainer).toHaveBeenCalledTimes(operator ? 0 : 1);
  fireEvent.click(screen.getByRole("button",{name:"Test World"}));
  await screen.findByText("Reply saved.");
  expect(requests.map(r=>r.owner_scope.world_id)).toEqual(["world"]);
  expect(listWorldContainers).toHaveBeenCalledTimes(operator ? 3 : 1);
  expect(getHostedWorldContainer).toHaveBeenCalledTimes(operator ? 0 : 2);
});

it.each(["list","verification"])("offers recovery after a stalled %s and ignores the late result",async stage=>{
  worldAccess(false);
  let late!:()=>void;
  vi.useFakeTimers();
  try {
    if (stage==="list") vi.mocked(listWorldContainers).mockImplementation(()=>new Promise(resolve=>{
      late=()=>resolve({...catalog,records:[sibling]});
    }));
    else vi.mocked(getHostedWorldContainer).mockImplementation(()=>new Promise(resolve=>{
      late=()=>resolve(managedWorld);
    }));
    render(app("/"));
    openDock();
    send("First question");
    await act(async()=>vi.advanceTimersByTimeAsync(10_000));
    expect(screen.getByRole("button",{name:"Check Worlds again"})).toBeEnabled();
  } finally {vi.useRealTimers();}
  worldAccess(false);
  send("Follow-up",true);
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  const reads=history.mock.calls.length;
  await act(async()=>late());
  expect(history.mock.calls.length).toBe(reads);
  expect(requests.map(r=>r.message)).toEqual(["First question","Follow-up"]);
  expect(requests.every(r=>r.owner_scope.world_id==="world")).toBe(true);
});

it("retains undispatched Home messages only in their verified World during a thread lookup",async()=>{
  worldAccess(false);
  history.mockImplementation(()=>new Promise(()=>{}));
  const view=render(app("/"));
  openDock();
  send("Private question for the first World.");
  await waitFor(()=>expect(history).toHaveBeenCalled());
  send("And a follow-up.",true);
  scope.world=sibling.world_id;
  vi.mocked(getHostedWorldContainer).mockResolvedValue(sibling);
  view.rerender(app("/?world=elsewhere"));
  await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  expect(screen.queryByText("Private question for the first World.")).toBeNull();
  expect(screen.queryByText("And a follow-up.")).toBeNull();
  expect(requests).toHaveLength(0);
  scope.world=managedWorld.world_id;
  vi.mocked(getHostedWorldContainer).mockResolvedValue(managedWorld);
  view.rerender(app("/?world=world"));
  await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  expect(screen.getByText("Private question for the first World.")).toBeInTheDocument();
  expect(screen.getByText("And a follow-up.")).toBeInTheDocument();
  expect(requests).toHaveLength(0);
});

it("never transfers a pending question to a later explicit World",async()=>{
  worldAccess(false);
  let finish!:()=>void;
  vi.mocked(listWorldContainers).mockImplementation(()=>new Promise(resolve=>{finish=()=>resolve({...catalog,records:[sibling]});}));
  const view=render(app("/"));
  openDock();
  send("An unscoped question");
  view.rerender(app("/?world=world"));
  await act(async()=>finish());
  expect(requests).toHaveLength(0);
  expect(screen.getByText("An unscoped question")).toBeInTheDocument();
  send("New question");
  await screen.findByText("Reply saved.");
  expect(requests.map(r=>r.message)).toEqual(["New question"]);
});

it("waits for a new open after losing the explicit World while collapsed",async()=>{
  worldAccess(false);
  const view=render(app("/?world=world"));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.click(screen.getByRole("button",{name:"Close conversation"}));
  vi.mocked(getHostedWorldContainer).mockRejectedValueOnce(new Error("Unavailable"));
  view.rerender(app("/?world=elsewhere"));
  await waitFor(()=>expect(screen.queryByRole("button",{name:"Open conversation"})).toBeNull());
  view.rerender(app("/"));
  expect(listWorldContainers).not.toHaveBeenCalled();
  openDock();
  expect(listWorldContainers).toHaveBeenCalledTimes(1);
  send("What happened next?");
  await screen.findByText("Reply saved.");
  expect(requests).toHaveLength(1);
});

it("does not read conversation history for an unverified requested World on Home",async()=>{
  vi.mocked(getHostedWorldContainer).mockResolvedValue({...managedWorld,world_id:"different"});
  render(app("/?world=world"));
  await act(async()=>{});
  expect(screen.queryByRole("button",{name:"Open conversation"})).toBeNull();
  expect(getHostedWorldContainer).toHaveBeenCalled();
  expect(screen.queryByRole("textbox",{name:"Message DungeonBuddy"})).toBeNull();
  expect(history).not.toHaveBeenCalled();
  expect(requests).toHaveLength(0);
});

const catalog={schema_version:"dmb_world_container_registry_v1" as const,records:[managedWorld]};
function worldAccess(operator:boolean) {
  scope.operator=operator;
  vi.mocked(getHostedWorldContainer).mockResolvedValue(managedWorld);
  vi.mocked(listWorldContainers).mockResolvedValue(catalog);
}

it.each([[false,"document"],[false,"world"],[true,"document"],[true,"world"]] as const)(
  "keeps the authorized conversation when Build fails (local %s, %s settles first)",async(operator,first)=>{
  worldAccess(operator);
  const view=render(app("/?world=world"));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  const original=await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  send("Where did we leave off?");
  await screen.findByText("Reply 1");
  let verify!:()=>void, fail!:()=>void;
  if (operator) vi.mocked(listWorldContainers).mockImplementationOnce(()=>new Promise(resolve=>{
    verify=()=>resolve(catalog);
  }));
  else vi.mocked(getHostedWorldContainer).mockImplementationOnce(()=>new Promise(resolve=>{
    verify=()=>resolve(managedWorld);
  }));
  vi.mocked(getWorkspaceDocumentAny).mockImplementationOnce(()=>new Promise((_,reject)=>{
    fail=()=>reject(new Error("Missing document"));
  }));
  view.rerender(app("/build?world=world&documentId=missing"));
  await act(async()=>first==="document" ? fail() : verify());
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBe(original);
  send("What was left unresolved?",true);
  await act(async()=>first==="document" ? verify() : fail());
  await screen.findByText("Missing document");
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBe(original);
  expect(requests).toHaveLength(1);
  await act(async()=>release());
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests.map(r=>r.surface.surface_id)).toEqual(["workspace","workspace"]);
  expect(requests[1].origin_work).toBeUndefined();
  expect(textBetween).not.toHaveBeenCalled();
});

it.each(["mismatch","denied","account change"] as const)("retires the previous World during a stalled document on %s",async reason=>{
  const lookup=vi.mocked(getHostedWorldContainer).mockResolvedValue(managedWorld);
  const view=render(app("/?world=world"));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  send("A private question.");
  await screen.findByText("Reply saved.");
  const reads=history.mock.calls.length;
  vi.mocked(getWorkspaceDocumentAny).mockImplementation(()=>new Promise(()=>{}));
  if (reason==="account change") {
    scope.subject="another-gm";
    lookup.mockImplementation(()=>new Promise(()=>{}));
  } else if (reason==="denied") lookup.mockRejectedValue(new Error("Access denied"));
  else lookup.mockResolvedValue({...managedWorld,world_id:"different"});
  view.rerender(app("/build?world=world&documentId=stalled"));
  await act(async()=>{});
  expect(screen.queryByRole("textbox",{name:"Message DungeonBuddy"})).toBeNull();
  expect(screen.queryByText("A private question.")).toBeNull();
  expect(history.mock.calls.length).toBe(reads);
});

it.each([false,true])("admits only conversation while a Build document is stalled (local %s)",async operator=>{
  worldAccess(operator);
  vi.mocked(getWorkspaceDocumentAny).mockImplementation(()=>new Promise(()=>{}));
  render(app("/build?world=world&documentId=slow"));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  send("What is the next clue?");
  await screen.findByText("Reply saved.");
  expect(requests[0].surface.surface_id).toBe("workspace");
  expect(screen.queryByText("App Build page")).toBeNull();
});

// Keep BuddyApp, World admission, Adventure navigation and the conversation dock real.
// Pages publish their normal registrations. The stream, persistence and identity use this suite's doubles.
vi.mock("../planSurface/PlanSurfacePage",()=>({
  PlanWorkspace:()=> <><span>Locked Adventure document</span><Document surface="plan" editable={false}/></>,
}));
vi.mock("../playSurface/PlaySurfacePage",()=>({
  RunWorkspace:()=> <><span>Active Adventure session</span><SavedRun/></>,
}));

it("keeps one thread through an in-flight Build reply, locked Adventure, play, Build reload and Home",async()=>{
  worldAccess(false);
  const build="/build?world=world";
  const view=render(app(build));
  await screen.findByText("App Build page");
  openDock();
  const composer=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  const original=await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  let finish!:()=>void;
  barrier=new Promise(resolve=>{finish=resolve;});
  // The workspace may report editor state on the page, never as a chat prerequisite.
  const expectDeliveryOnly=(...statuses:string[])=>{
    const dock=within(screen.getByRole("region",{name:"Conversation"}));
    expect(dock.queryAllByRole("alert")).toHaveLength(0);
    expect(dock.queryAllByRole("status").map(node=>node.textContent)).toEqual(statuses);
  };
  send("What could complicate a watchtower climb?");
  await screen.findByText("Reply 1");
  expectDeliveryOnly("Buddy is replying…");
  view.rerender(app("/adventure?world=world"));
  await screen.findByText("Locked Adventure document");
  expect(composer()).toBe(original);
  expectDeliveryOnly("Buddy is replying…");
  send("Correction. The tower itself fears heights.",true);
  expectDeliveryOnly("Buddy is replying…","Waiting to send.");
  expect(requests).toHaveLength(1);
  await act(async()=>finish());
  await waitFor(()=>expectDeliveryOnly("Reply saved.","Reply saved."));

  view.rerender(app("/adventure?world=world&mode=run"));
  await screen.findByText("Active Adventure session");
  expect(composer()).toBe(original);
  send("What could the party try?");
  await waitFor(()=>expectDeliveryOnly("Reply saved.","Reply saved.","Reply saved."));
  view.rerender(app(build));
  await screen.findByText("App Build page");
  expect(composer()).toBe(original);
  view.unmount();

  const restored=render(app(build));
  await screen.findByText("App Build page");
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  await screen.findByText("Reply 3");
  expect(screen.getByText("Correction. The tower itself fears heights.")).toBeVisible();
  expect(requests).toHaveLength(3);
  expectDeliveryOnly();
  const reloaded=composer();
  send("How could that change the climb?",true);
  await waitFor(()=>expectDeliveryOnly("Reply saved."));
  restored.rerender(app("/?world=world"));
  expect(composer()).toBe(reloaded);
  send("Give me a gentler option.");
  await waitFor(()=>expect(saved).toHaveLength(5));
  expect(await screen.findByText("Reply 5")).toBeVisible();
  await waitFor(()=>expectDeliveryOnly("Reply saved.","Reply saved."));

  expect(requests.map(r=>r.surface.surface_id)).toEqual(["build","plan","play","build","workspace"]);
  expect(requests.map(r=>r.origin_work?.work.object_id)).toEqual(["bridge",undefined,"journey","bridge",undefined]);
  expect(requests.map(r=>r.conversation_baseline.expected_active_conversation_id)).toEqual(Array(5).fill(thread));
  expect(new Set(requests.map(r=>r.turn_id)).size).toBe(5);
  expect(requests.slice(2).map(r=>r.conversation_baseline.observed_reply_id))
    .toEqual(saved.slice(1,4).map(row=>row.turn_id));
  expect(saved.map(row=>row.user_text)).toEqual(requests.map(request=>request.message));
  expect(textBetween).not.toHaveBeenCalled();
  expect(drafts).toEqual([]);
  expect(postWorldAgentNewConversation).not.toHaveBeenCalled();
});

it.each([true,false])("registers a fourth workspace on the World host (reader retained %s)",async retained=>{
  worldAccess(false);
  scope.routing=true;
  const excerpt={title:"Map",text:"Private map",selection:"map",truncated:false};
  const read=vi.fn(()=>excerpt);
  const map={...atlas,draftReader:{current:()=>true,read}};
  const host=(withReader:boolean)=><SelectedWorldProvider locationSnapshot="/combat?world=world">
    <WorldConversationHost route="combat" pageAdmitted workspace={withReader ? map : atlas}>
      <div>Atlas fixture</div>
    </WorldConversationHost>
  </SelectedWorldProvider>;
  const view=render(host(true));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  const input=await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  let ask!:()=>void;
  requestDraft=new Promise(resolve=>{ask=resolve;});
  send("What is on the map?");
  await waitFor(()=>expect(requests).toHaveLength(1));
  expect(read).not.toHaveBeenCalled();
  expect(new Headers(vi.mocked(apiFetch).mock.calls[0][1]?.headers).get("X-Buddy-Draft-Stream")).toBe("1");
  if (!retained) view.rerender(host(false));
  await act(async()=>ask());
  await screen.findByText("Reply saved.");
  expect(read).toHaveBeenCalledTimes(retained ? 1 : 0);
  expect(drafts).toEqual([retained ? excerpt : null]);
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBe(input);
  requestDraft=undefined;
  send("Imagine a crossing instead.",true);
  await screen.findByText("Reply 2");
  expect(requests.map(r=>r.surface)).toEqual(Array(2).fill({surface_id:"workspace",instance_id:"atlas"}));
  expect(requests[1].conversation_baseline.observed_reply_id).toBe(saved[0].turn_id);
  expect(requests.every(r=>r.origin_work===undefined && r.primary_work===null)).toBe(true);
  expect(read).toHaveBeenCalledTimes(retained ? 1 : 0);
});

it("keeps one live conversation through BuddyApp Home, Build and Home again",async()=>{
  vi.mocked(getHostedWorldContainer).mockResolvedValue(managedWorld);
  const view=render(app("/?world=world"));
  fireEvent.click(await screen.findByRole("button",{name:"Open conversation"}));
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  const original=await screen.findByRole("textbox",{name:"Message DungeonBuddy"});
  send("Which threats did I actually run last session?");
  await screen.findByText("Reply 1");
  view.rerender(app("/build?world=world"));
  await screen.findByText("App Build page");
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBe(original);
  send("I meant the previous session.",true);
  view.rerender(app("/?world=world"));
  expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBe(original);
  expect(requests).toHaveLength(1);
  await act(async()=>release());
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests.map(r=>r.surface.surface_id)).toEqual(["workspace","build"]);
  expect(requests[0].origin_work).toBeUndefined();
  expect(requests[1].origin_work?.work.object_id).toBe("bridge");
  expect(saved.map(row=>row.user_text)).toEqual(requests.map(request=>request.message));
  expect(textBetween).not.toHaveBeenCalled();
});

function page(route:AppRouteKey) {
  return <StrictMode><WorldWorkspaceLayout route={route} pageAdmitted Conversation={RegisteredWorldConversation}>
    <div>Page without a document</div>
  </WorldWorkspaceLayout></StrictMode>;
}

const routes = {
  index:"workspace",graph:"workspace",surface:"workspace",ingest:"workspace",players:"workspace",
  combat:"workspace",statblock:"workspace",build:"build",plan:"plan",play:"play",
} as const satisfies Record<AppRouteKey,DiscussionRequest["surface"]["surface_id"]>;

it.each(Object.entries(routes))("takes a first question on the managed %s route without a page adapter",async(route,surface)=>{
  const view=render(page(route as AppRouteKey));
  send("Which threats did I actually run last session?");
  await screen.findByText("Reply saved.");
  expect(requests[0].surface.surface_id).toBe(surface);
  expect(requests[0].origin_work).toBeUndefined();
  expect(requests[0].primary_work).toBeNull();
  view.rerender(page(route==="index"?"combat":"index"));
  send("I meant the session before that.",true);
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests).toHaveLength(2);
  expect(requests[1].conversation_baseline.observed_reply_id).toBe(saved[0].turn_id);
  expect(requests[1].conversation_baseline.expected_active_conversation_id).toBe(thread);
});

it("keeps a reply in flight and separates unsent text on pages without adapters",async()=>{
  const view=render(page("index"));
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  send("Who actually took part?",true);
  await screen.findByText("Reply 1");
  const input=()=>screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input(),{target:{value:"Home thought"}});
  view.rerender(page("combat"));
  expect(input()).toHaveValue("");
  send("Which ones were only prepared?");
  view.rerender(page("index"));
  expect(input()).toHaveValue("Home thought");
  expect(requests).toHaveLength(1);
  await act(async()=>release());
  await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(2));
  expect(requests.map(r=>r.surface.instance_id)).toEqual(["admission-index","admission-combat"]);
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
});

it.each(["build","plan","play"] as const)("preserves text entered before the admitted %s route publishes work",async route=>{
  const view=render(<StrictMode><WorldWorkspaceLayout route={route} pageAdmitted Conversation={RegisteredWorldConversation}>
    <div>Loading editor</div>
  </WorldWorkspaceLayout></StrictMode>);
  const input=screen.getByRole("textbox",{name:"Message DungeonBuddy"});
  fireEvent.change(input,{target:{value:"A thought before the editor appears."}});
  view.rerender(shell(route));
  expect(input).toHaveValue("A thought before the editor appears.");
  fireEvent.keyDown(input,{key:"Enter"});
  await screen.findByText("Reply saved.");
  expect(requests.map(r=>r.message)).toEqual(["A thought before the editor appears."]);
});

it.each(["plan","graph"] as const)("keeps formatted evidence and its qualification on first display and reload from %s",async origin=>{
  const fixture=await savedCitationPreviewFixture(origin==="plan"?"plan":"workspace");
  const fact="The **River crossing** notes mention a ferryman.";
  const limit="The retrieved evidence does not establish all the requested details.";
  const answer=fact+"\n"+limit;
  const record={world_id:"world",read_id:crypto.randomUUID(),record_sha256:"a".repeat(64),
    title:"River crossing",source:"scene_note" as const,ended_at:"2026-10-16T12:45:00+00:00"};
  cited={...fixture,answer,preview:{...fixture.preview,native_body_citations:[],answer_segments:[
    {...record,kind:"session_record_claim",text:fact,quote_sha256:await nativeTextDigest("The ferry.")},
    {kind:"limitation",text:limit},
  ]}};
  const view=render(origin==="plan"?shell("plan"):fourth(atlas,true,"graph"));
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  send("Who was there?");
  const reply=()=>document.querySelector("[data-conversation-reply]")!;
  await waitFor(()=>expect(reply()).toHaveTextContent("River crossing"));
  expect(reply().querySelector("strong")).toHaveTextContent("River crossing");
  expect(reply()).toHaveTextContent(limit);
  await act(async()=>release());
  await screen.findByText("Reply saved.");
  const inspect=async()=>{
    await screen.findByRole("button",{name:"Read Session note · River crossing · 2026-10-16"});
    expect(reply().querySelector("strong")).toHaveTextContent("River crossing");
    expect(reply()).toHaveTextContent(limit);
    expect(reply().textContent).not.toContain("**");
    expect(reply().textContent?.split(limit)).toHaveLength(2);
    return reply().textContent;
  };
  const first=await inspect();
  expect(saved[0].assistant_text).toBe(answer);
  view.unmount();
  render(shell("build"));
  expect(await inspect()).toBe(first);
  expect(requests).toHaveLength(1);
});

it("keeps the original Send and correction through Home, Build, both Adventure contexts, Graph, Players and Combat",async()=>{
  const workspace=(route:"index"|"graph"|"players"|"combat")=>
    fourth(registerWorkspace("user:gm","world",route),true,route);
  const view=render(workspace("index"));
  send("A lantern marks the crossing.");
  await screen.findByText("Reply saved.");
  let release!:()=>void;
  barrier=new Promise(resolve=>{release=resolve;});
  view.rerender(shell("build"));
  send("Correction. It marks the safe route away.");
  await screen.findByText("Reply 2");
  view.rerender(shell("plan",true,false));
  await act(async()=>release());
  for(const [index,route] of (["plan","play","graph","players","combat"] as const).entries()){
    view.rerender(route==="plan"||route==="play"?shell(route,true,false):workspace(route));
    send(["Who set the light?","What might they see?","How does that connect?","Who else would know?","What might interrupt them?"][index]);
    await waitFor(()=>expect(screen.getAllByText("Reply saved.")).toHaveLength(index+3));
  }
  expect(requests.map(r=>r.surface.surface_id==="workspace"?r.surface.instance_id:r.surface.surface_id))
    .toEqual(["index","build","plan","play","graph","players","combat"]);
  expect(requests.every(r=>r.conversation_baseline.expected_active_conversation_id===thread)).toBe(true);
  expect(requests.slice(1).map(r=>r.conversation_baseline.observed_reply_id)).toEqual(saved.slice(0,-1).map(r=>r.turn_id));
  view.unmount();
  render(workspace("index"));
  await screen.findByText("Reply 7");
  expect(screen.getByText("Correction. It marks the safe route away.")).toBeVisible();
  expect(requests).toHaveLength(7);
});

it.each(["open","denied","stale","self","prose","duplicate"])("checks same-session links after reload (%s)",async mode=>{
  const fixture=await savedCitationPreviewFixture("workspace");
  const segments=[
    {kind:"session_record_claim",text:"Scout stayed behind.",source:"scene_note",quote:"Scout stayed behind."},
    {kind:"discussion",text:"You can reuse the scout."},
    {kind:"session_record_claim",text:"Scout was prepared.",source:"prepared_roster",quote:"Docks: Scout"},
  ];
  const records=segments.map(({source})=>({world_id:"world",read_id:crypto.randomUUID(),record_sha256:"b".repeat(64),
    title:"River crossing",source,ended_at:"2026-10-16T12:45:00+00:00"}));
  const answer=segments.map(s=>s.text).join("\n");
  const answer_segments=await Promise.all(segments.map(async({kind,text,quote},i)=>quote?
    {...records[i],kind,text,quote_sha256:await nativeTextDigest(quote)}:{kind,text}));
  cited={...fixture,answer,preview:{...fixture.preview,native_body_citations:[],answer_segments}};
  const view=render(placed("fourth"));
  send("Who fought?");
  await screen.findByText("Reply saved.");
  view.unmount();
  render(shell("build"));
  const open=await screen.findByRole("button",{name:/^Read Session note/});
  const turn=saved[0].turn_id;
  const response=(i:number,related_indices:number[])=>({...records[i],turn_id:turn,segment_index:i,
    quote:segments[i].quote,related_indices});
  const fetch=vi.mocked(apiFetch);
  fetch.mockResolvedValueOnce(response(0,mode==="self"?[0]:mode==="prose"?[1]:mode==="duplicate"?[2,2]:[2]));
  fireEvent.click(open);
  if(["self","prose","duplicate"].includes(mode)){
    expect(await screen.findByText(/The exact cited passage is unavailable/)).toBeVisible();
    expect(screen.queryByRole("group",{name:/Also cited/})).toBeNull();
    return;
  }
  const link=await screen.findByRole("button",{name:"Open citation 2, Prepared combat roster"});
  expect(fetch).toHaveBeenLastCalledWith(expect.stringContaining("/session-records/0/"+records[0].read_id+"?include_context=true&include_related=true"));
  let resolve!:(value:unknown)=>void;
  fetch.mockReturnValueOnce(new Promise(r=>{resolve=r;}));
  link.focus();
  await userEvent.keyboard("{Enter}");
  expect(screen.getByRole("button",{name:"Close passage"})).toHaveFocus();
  expect(fetch).toHaveBeenLastCalledWith(expect.stringContaining("/session-records/2/"+records[2].read_id+"?include_context=true&include_related=true"));
  if(mode==="stale")fireEvent.click(screen.getByRole("button",{name:"Close passage"}));
  await act(async()=>resolve(mode==="denied"?null:response(2,[0])));
  if(mode!=="stale")expect(screen.getByRole("button",{name:"Close passage"})).toHaveFocus();
  if(mode==="open")expect(await screen.findByText("Docks: Scout")).toBeVisible();
  else {
    if(mode==="denied")expect(await screen.findByText(/The exact cited passage is unavailable/)).toBeVisible();
    expect(screen.queryByText("Docks: Scout")).toBeNull();
  }
});

it("opens the exact document, reverses its original turn and reopens the undone result",async({onTestFinished})=>{
  const matching=vi.fn(),other=vi.fn();
  onTestFinished(watchDocumentReceipts("world",thread,matching));
  onTestFinished(watchDocumentReceipts("world",choiceKey,other));
  onTestFinished(watchDocumentReceipts("other",thread,other));
  effect="document";
  loseTerminal=true;
  const view=render(shell("plan"));
  send("Correct the saved recap.");
  const link=await screen.findByRole("link",{name:"Open Session 32 ↗"});
  expect(link).toHaveAttribute("href","/build?world=world&documentId="+thread);
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
  expect(screen.queryByText(/^Chat only[.]/)).toBeNull();
  view.unmount();
  const reloaded=render(fourth());
  expect(matching).toHaveBeenCalledTimes(1);
  const undo=await screen.findByRole("button",{name:"Undo"});
  expect(screen.queryByText(/^Chat only[.]/)).toBeNull();
  const turn=saved[0].turn_id;
  expect(screen.getByRole("link",{name:"Show change ↗"})).toHaveAttribute(
    "href","/build?world=world&documentId="+thread+"&savedPassage="+turn);
  const inverse={operation_id:crypto.randomUUID(),receipt:crypto.randomUUID()};
  history.mockResolvedValueOnce({response:Response.json({turn_id:turn,undo:inverse})} as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  fireEvent.click(undo);
  await screen.findByText("Undone");
  expect(history).toHaveBeenCalledWith("/api/live/agent/worlds/world/conversations/"+thread+"/turns/"+turn+"/undo",
    expect.objectContaining({method:"POST"}));
  reloaded.unmount();
  const receipt=saved[0].saved_document as {change:Record<string,unknown>};
  receipt.change.undo=inverse;
  render(shell("build"));
  await screen.findByText("Undone");
  expect(screen.queryByRole("button",{name:"Undo"})).toBeNull();
  expect(screen.queryByRole("link",{name:"Open Session 32 ↗"})).toBeNull();
  expect(screen.queryByRole("link",{name:"Show change ↗"})).toBeNull();
  fireEvent.click(screen.getByText("View revisions"));
  expect(screen.getByText("Session 32 · revision 2")).toBeVisible();
  expect(matching).toHaveBeenCalledTimes(2);
  expect(other).not.toHaveBeenCalled();
});

it.each(["select","cancel"])("distinguishes the Cancel campaign from cancellation after navigation (%s)",async action=>{
  effect="choice";
  const view=render(shell("plan"));
  send("Save a session recap.");
  await screen.findByRole("group",{name:"Which watcher?"});
  view.unmount();
  const question_turn=saved[0].turn_id;
  saved[0].user_question={question_turn,mode:"choose",surfaces:["plan","workspace"],
    prompt:"Where should I save this recap?",preview:"Crossing · Session 32",consequence:"Save a new page.",
    choices:[choiceKey,crypto.randomUUID()].map((key,i)=>({key,name:i?"C2":"Cancel",
      kind:"Campaign",detail:"",view:null}))};
  render(fourth());
  const pick=await screen.findByRole("button",{name:"Save to Cancel"});
  expect(screen.queryByLabelText("Your answer")).toBeNull();
  const cancel=screen.getByRole("button",{name:"Cancel"});
  if(action==="cancel"){
    fireEvent.click(cancel);
    await waitFor(()=>expect(requests[1]?.message).toBe("Cancel request"));
    expect(requests[1].conversation_baseline.question_answer).toEqual({question_turn,action:"cancel"});
    return;
  }
  fireEvent.click(pick);
  await waitFor(()=>expect(requests[1]?.message).toBe("Cancel · Campaign"));
  expect(requests[1].conversation_baseline.question_answer).toEqual({question_turn,action:"select",key:choiceKey});
});


it.each([true,false])("joins chat Undo to the original document even after terminal loss (%s)",async lost=>{
  const matching=vi.fn();
  const stop=watchDocumentReceipts("world",thread,matching);
  try {
    effect="document";
    render(shell("plan"));
    send("Save the change.");
    await screen.findByRole("button",{name:"Undo"});
    expect(matching).toHaveBeenCalledTimes(1);
    effect="undoDocument";
    loseTerminal=lost;
    send("Undo that.");
    await screen.findByText("Undone");
    expect(screen.queryByRole("button",{name:"Undo"})).toBeNull();
    expect(screen.queryByRole("link",{name:"Open Session 32 ↗"})).toBeNull();
    expect(matching).toHaveBeenCalledTimes(2);
    expect(requests).toHaveLength(2);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(lost?1:0);
  } finally { stop(); }
});

it("refreshes only a matching open draft and ignores a late result after transfer",async()=>{
  render(shell("build"));
  effect="drafts";
  send("Give me two editable drafts.");
  const open=await screen.findByRole("button",{name:"Open draft 2"});
  const normal=history.getMockImplementation()!;
  let reads=0;
  let finish!:()=>void;
  const pending=new Promise<void>(resolve=>{finish=resolve;});
  history.mockImplementation(async(path,init,...rest)=>{
    if(!String(path).includes("/drafts/")) return normal(path,init,...rest);
    const read=++reads;
    if(read===2) await pending;
    return respond({revision:read===1?2:4,markdown:read===1?"First":read===2?"Late":"Latest"});
  });
  fireEvent.click(open);
  await screen.findByDisplayValue("First");
  effect="editFirst";
  send("Edit draft one.");
  await screen.findByText("Reply 2");
  expect(reads).toBe(1);
  effect="editSecond";
  send("Edit draft two.");
  await waitFor(()=>expect(reads).toBe(2));
  fireEvent.click(await screen.findByRole("button",{name:"Open draft 2"}));
  await screen.findByDisplayValue("Latest");
  await act(async()=>{finish();await pending;});
  expect(screen.getAllByRole("textbox",{name:"Draft 2 Markdown"})).toHaveLength(1);
  expect(screen.getByDisplayValue("Latest")).toBeTruthy();
});

it("pins the saved lineup from the focused card only while settled",async()=>{
  const card={worldId:scope.world,documentId:"crossing",sceneId:"scene:bell",sceneTitle:"Bell",
    canCreate:false,objectRevision:null,contentSha256:null};
  const read=vi.spyOn(templates,"getSceneTemplate").mockImplementation(async context=>({
    scene_present:true,
    binding:{schema_version:"dmb_scene_template_binding_v1",world_id:scope.world,encounter_id:choiceKey,
      origin:{document_id:"crossing",scene_id:context.sceneId}},
    encounter:{world_id:scope.world,encounter_id:choiceKey,revision:8,draft:{entities:[{}]}},
  } as templates.SceneTemplateView));
  const host=(clean:boolean,sceneId="scene:bell")=>savedView("plan",3,false,clean,undefined,
    <CardCombatLink context={{...card,sceneId}}/>);
  try {
    const view=render(host(true));
    await screen.findByRole("link",{name:"Open combat (1)"});
    send("Who's on this card's roster?");
    await screen.findByText("Reply 1");
    expect(requests[0].saved_lineup).toEqual({encounter_id:choiceKey,revision:8});
    let release!:()=>void;
    const original=await read.mock.results[0].value;
    read.mockImplementationOnce(async()=>{
      await new Promise<void>(resolve=>{release=resolve;});
      return {...original,encounter:{...original.encounter,revision:9}};
    });
    act(()=>refreshCardEncounter(card));
    send("Is it refreshed?");
    await screen.findByText("Reply 2");
    expect(requests[1]).not.toHaveProperty("saved_lineup");
    await act(async()=>release());
    send("And after refresh?");
    await screen.findByText("Reply 3");
    expect(requests[2].saved_lineup?.revision).toBe(9);
    view.rerender(host(false));
    send("And now?");
    await screen.findByText("Reply 4");
    expect(requests[3]).not.toHaveProperty("saved_lineup");
    view.rerender(host(true,"scene:other"));
    await screen.findByRole("link",{name:"Open combat (1)"});
    send("And here?");
    await screen.findByText("Reply 5");
    expect(requests[4]).not.toHaveProperty("saved_lineup");
  } finally { read.mockRestore(); }
});

it("releases the saved lineup when Tracker is no longer settled or belongs to another World",async()=>{
  function Tracker({world,dirty}:{world:string;dirty:boolean}){
    usePublishLineup(world,dirty?null:{encounter_id:choiceKey,revision:3});
    return null;
  }
  const host=(world:string,dirty=false)=><WorldWorkspaceLayout route="combat" pageAdmitted Conversation={RegisteredWorldConversation}>
    <Tracker world={world} dirty={dirty}/>
  </WorldWorkspaceLayout>;
  const view=render(host(scope.world));
  send("Who's in this encounter?");
  await screen.findByText("Reply 1");
  expect(requests[0].saved_lineup).toEqual({encounter_id:choiceKey,revision:3});
  view.rerender(host(scope.world,true));
  send("And now?");
  await screen.findByText("Reply 2");
  expect(requests[1]).not.toHaveProperty("saved_lineup");
  view.rerender(host("other"));
  send("And here?");
  await screen.findByText("Reply 3");
  expect(requests[2]).not.toHaveProperty("saved_lineup");
});
