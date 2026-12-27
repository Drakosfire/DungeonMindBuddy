import {act} from "@testing-library/react";
import {observeDocumentReceipt,playFieldKey} from "../../agentInteraction/documentReceipt";
import {fireEvent,render,screen,waitFor} from "@testing-library/react";
import {beforeEach,expect,it,vi} from "vitest";
import {SurfaceContextProvider,SurfaceContextHost} from "../../surfaceInteraction/contextHost";
import {SessionReviewPanel} from "./SessionReviewPanel";
import {TourRunProvider} from "../../guidedTour/RunScope";
import type {TourOwnerReading} from "../../guidedTour/GuidedTour";
import type {WorldPlayRunRecordV2} from "../../api/types";
import type {PlayRunContent} from "../playRunContentTypes";
const tourReadings=vi.hoisted(()=>new Map<string,TourOwnerReading>());
vi.mock("../../guidedTour/GuidedTour",()=>({useGuidedTour:()=>({captureScope:()=>null}),useTourOwnerReading:(reading:TourOwnerReading|null)=>{if(reading)tourReadings.set(reading.step,reading);}}));
import {readSessionReview,saveSessionReview,type SessionReview} from "./sessionReviewApi";
vi.mock("./sessionReviewApi",async original=>({...await original<typeof import("./sessionReviewApi")>(),readSessionReview:vi.fn(),saveSessionReview:vi.fn()}));
const tourRun={schema_version:'dmb_world_play_run_record_v2',world_id:'elderwyld',run_id:'run-a',run_revision:7,playable_artifact_id:'plan',playable_revision:3,playable_work_revision_id:'work-3',playable_content_sha256:'a'.repeat(64)} as WorldPlayRunRecordV2;
const content={world_id:'elderwyld',run_id:'run-a',origin:{playable_artifact_id:'plan',playable_revision:3,playable_work_revision_id:'work-3',playable_content_sha256:'a'.repeat(64)},edition_revision:0,edition_revision_id:null,content_sha256:"a".repeat(64),markdown:"Prepared: the town burns"} as PlayRunContent;
const ended={schema_version:"dmb_session_review_v1",world_id:"elderwyld",run_id:"run-a",revision:1,updated_at:"2026-10-28T00:00:00Z",status:"ended",final_thoughts:"A human recollection.",checkpoint:{run_revision:7,captured_at:"2026-10-19T00:00:00Z",content,progress:{notes_by_element_id:{"scene:gate":"The party bypassed Edge."}}}} as SessionReview;
function mount(blocked = false, title = () => "Approach", onSettledField=vi.fn()) {
  return render(<SurfaceContextProvider><TourRunProvider run={tourRun}>
    <SessionReviewPanel onSettledField={onSettledField} runId="run-a" worldId="elderwyld" runRevision={7} content={content} blocked={blocked}
      beats={[{ id: "beat:one", title: "Arrival", scenes: [{ id: "scene:gate", get title() { return title(); } }] }]}
      forks={[{ fork_id: "fork:one", title: "Detour" }]} />
    <SurfaceContextHost />
  </TourRunProvider></SurfaceContextProvider>);
}
beforeEach(()=>{tourReadings.clear();localStorage.clear();vi.resetAllMocks();window.history.replaceState({},"","/play?world=elderwyld&run=run-a");vi.mocked(readSessionReview).mockResolvedValue({world_id:"elderwyld",run_id:"run-a",review:null,source_changed:false});vi.mocked(saveSessionReview).mockResolvedValue(ended)});
it("requires an explicit end with exact saved source and blocks local edits",async()=>{
 mount(true);fireEvent.click(screen.getByRole("button",{name:"End session",exact:true}));
 expect(await screen.findByRole("button",{name:"Finish session"})).toBeDisabled();expect(saveSessionReview).not.toHaveBeenCalled();
});
it("ends with optional reflections and autosaves later recollections separately",async()=>{
 mount();fireEvent.click(screen.getByRole("button",{name:"End session",exact:true}));
 fireEvent.change(await screen.findByLabelText("Final thoughts and recollections (optional)"),{target:{value:"A human recollection."}});
 fireEvent.click(screen.getByRole("button",{name:"Finish session"}));
 expect(await screen.findByLabelText("Final thoughts and recollections")).toHaveValue(ended.final_thoughts);
 expect(saveSessionReview).toHaveBeenCalledWith("run-a","elderwyld",expect.any(String),expect.objectContaining({action:"end",final_thoughts:"A human recollection.",expected_revision:0,expected_run_revision:7,expected_content_sha256:"a".repeat(64)}));
 expect(tourReadings.get("reflection")?.observation).toMatchObject({origin:"acknowledged",proof:{kind:"session-review",reviewRevision:1,checkpointRunRevision:7,contentRevision:0,contentRevisionId:null,commandId:expect.any(String)}});
 vi.mocked(saveSessionReview).mockResolvedValue({...ended,revision:2,final_thoughts:"I remember a survivor."});
 fireEvent.change(screen.getByLabelText("Final thoughts and recollections"),{target:{value:"I remember a survivor."}});
 await waitFor(()=>expect(saveSessionReview).toHaveBeenLastCalledWith("run-a","elderwyld",expect.any(String),expect.objectContaining({action:"save",expected_revision:1,final_thoughts:"I remember a survivor."})),{timeout:2000});
 expect(screen.queryByText("Prepared: the town burns")).not.toBeInTheDocument();
});
it("retains browser text on conflicting saved review and requires deliberate resolution",async()=>{
 vi.mocked(readSessionReview).mockResolvedValue({world_id:"elderwyld",run_id:"run-a",review:ended,source_changed:false});
 localStorage.setItem("dmb.session-reflections.elderwyld.run-a",JSON.stringify({revision:0,text:"My unsaved recollection"}));
 mount();expect(await screen.findByLabelText("Final thoughts and recollections")).toHaveValue("My unsaved recollection");
 expect(screen.getByRole("alert")).toHaveTextContent("Your text is retained");expect(saveSessionReview).not.toHaveBeenCalled();
});
it("recovers browser text even when the first server GET fails",async()=>{
 localStorage.setItem("dmb.session-reflections.elderwyld.run-a",JSON.stringify({revision:0,text:"Fresh memory, never overwrite"}));
 vi.mocked(readSessionReview).mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce({world_id:"elderwyld",run_id:"run-a",review:ended,source_changed:false});
 mount();fireEvent.click(screen.getByRole("button",{name:"End session",exact:true}));
 expect(await screen.findByRole("alert")).toHaveTextContent("offline");
 fireEvent.click(screen.getByRole("button",{name:"Reload saved review, keep my text"}));
 expect(await screen.findByLabelText("Final thoughts and recollections")).toHaveValue("Fresh memory, never overwrite");
 fireEvent.click(screen.getByRole("button",{name:"Keep my draft"}));
 expect(JSON.parse(localStorage.getItem("dmb.session-reflections.elderwyld.run-a")!).text).toBe("Fresh memory, never overwrite");
 expect(screen.getByLabelText("Final thoughts and recollections")).toHaveValue("Fresh memory, never overwrite");
});

it('does not credit a review checkpoint from another immutable Plan version',async()=>{
 vi.mocked(readSessionReview).mockResolvedValue({world_id:'elderwyld',run_id:'run-a',source_changed:false,review:{...ended,checkpoint:{...ended.checkpoint,content:{...content,origin:{...content.origin,playable_work_revision_id:'other-version'}}}}});
 mount();await screen.findByLabelText('Final thoughts and recollections');
 expect(tourReadings.get('reflection')?.status).toBe('unavailable');expect(tourReadings.get('reflection')?.observation).toBeUndefined();
});

it("resolves note labels only for ended sessions and reuses them while typing", async () => {
  const title = vi.fn(() => "Approach");
  const notes = { "beat:one": "First", "scene:gate": "Second", "fork:one": "Third", "missing": "Fourth" };
  vi.mocked(saveSessionReview).mockResolvedValue({
    ...ended, checkpoint: { ...ended.checkpoint, progress: { notes_by_element_id: notes } },
  });
  mount(false, title);
  fireEvent.click(screen.getByRole("button", { name: "End session" }));
  const finish = await screen.findByRole("button", { name: "Finish session" });
  expect(title).not.toHaveBeenCalled();
  fireEvent.click(finish);
  fireEvent.click(await screen.findByText("Original saved notes (4)"));
  for (const name of ["Arrival", "Approach", "Detour", "missing"]) {
    expect(screen.getByRole("heading", { name })).toBeVisible();
  }
  fireEvent.change(screen.getByLabelText("Final thoughts and recollections"), { target: { value: "Revised" } });
  expect(title).toHaveBeenCalledOnce();
});

it.each([false, true])("preserves edits made after Finish session dispatch (retry: %s)", async retry => {
  const key = "dmb.session-reflections.elderwyld.run-a";
  let finish!: (review: SessionReview) => void;
  const reply = new Promise<SessionReview>(resolve => { finish = resolve; });
  const save = vi.mocked(saveSessionReview);
  if (retry) save.mockRejectedValueOnce(new Error("Response lost"));
  save.mockReturnValueOnce(reply).mockResolvedValueOnce({ ...ended, revision: 2, final_thoughts: "Later edit" });
  mount();
  fireEvent.click(screen.getByRole("button", { name: "End session" }));
  const input = await screen.findByLabelText("Final thoughts and recollections (optional)");
  fireEvent.change(input, { target: { value: ended.final_thoughts } });
  fireEvent.click(screen.getByRole("button", { name: "Finish session" }));
  if (retry) {
    const retryButton = await screen.findByRole("button", { name: "Retry same save" });
    fireEvent.change(input, { target: { value: "Later edit" } });
    fireEvent.click(retryButton);
    expect(save.mock.calls[1]).toEqual(save.mock.calls[0]);
  } else {
    fireEvent.change(input, { target: { value: "Later edit" } });
  }
  finish(ended);
  expect(await screen.findByLabelText("Final thoughts and recollections")).toHaveValue("Later edit");
  expect(JSON.parse(localStorage.getItem(key)!)).toEqual({ revision: 1, text: "Later edit" });
  await waitFor(() => expect(save).toHaveBeenLastCalledWith("run-a", "elderwyld", expect.any(String),
    expect.objectContaining({ action: "save", expected_revision: 1, final_thoughts: "Later edit" })), { timeout: 2000 });
  expect(localStorage.getItem(key)).toBeNull();
});

it("keeps another tab's draft when a review response arrives", async () => {
  const key = "dmb.session-reflections.elderwyld.run-a";
  mount();
  fireEvent.click(screen.getByRole("button", { name: "End session" }));
  fireEvent.change(await screen.findByLabelText("Final thoughts and recollections (optional)"),
    { target: { value: ended.final_thoughts } });
  fireEvent.click(screen.getByRole("button", { name: "Finish session" }));
  const other = JSON.stringify({ revision: 0, text: "Other tab" });
  localStorage.setItem(key, other);
  await screen.findByLabelText("Final thoughts and recollections");
  expect(localStorage.getItem(key)).toBe(other);
});

it("retains reflections typed while reopening as a draft for the next finish", async () => {
  vi.mocked(readSessionReview).mockResolvedValue({
    world_id: "elderwyld", run_id: "run-a", review: ended, source_changed: false,
  });
  let reopen!: (review: SessionReview) => void;
  vi.mocked(saveSessionReview).mockReturnValueOnce(new Promise(resolve => { reopen = resolve; }));
  mount();
  const input = await screen.findByLabelText("Final thoughts and recollections");
  fireEvent.click(screen.getByRole("button", { name: "Reopen play" }));
  fireEvent.change(input, { target: { value: "Remember the gate" } });
  reopen({ ...ended, status: "playing", revision: 2 });
  expect(await screen.findByLabelText("Final thoughts and recollections (optional)")).toHaveValue("Remember the gate");
  expect(JSON.parse(localStorage.getItem("dmb.session-reflections.elderwyld.run-a")!))
    .toEqual({ revision: 2, text: "Remember the gate" });
  expect(saveSessionReview).toHaveBeenCalledOnce();
});

it("carries another edit through a pending autosave at the new revision", async () => {
  const key = "dmb.session-reflections.elderwyld.run-a";
  vi.mocked(readSessionReview).mockResolvedValue({
    world_id: "elderwyld", run_id: "run-a", review: ended, source_changed: false,
  });
  let acknowledge!: (review: SessionReview) => void;
  const save = vi.mocked(saveSessionReview)
    .mockReturnValueOnce(new Promise(resolve => { acknowledge = resolve; }))
    .mockResolvedValueOnce({ ...ended, revision: 3, final_thoughts: "Third" });
  mount();
  const input = await screen.findByLabelText("Final thoughts and recollections");
  fireEvent.change(input, { target: { value: "Second" } });
  await waitFor(() => expect(save).toHaveBeenCalledOnce(), { timeout: 2000 });
  fireEvent.change(input, { target: { value: "Third" } });
  acknowledge({ ...ended, revision: 2, final_thoughts: "Second" });
  await waitFor(() => expect(JSON.parse(localStorage.getItem(key)!)).toEqual({ revision: 2, text: "Third" }));
  expect(input).toHaveValue("Third");
  await waitFor(() => expect(save).toHaveBeenLastCalledWith("run-a", "elderwyld", expect.any(String),
    expect.objectContaining({ action: "save", expected_revision: 2, final_thoughts: "Third" })), { timeout: 2000 });
  expect(localStorage.getItem(key)).toBeNull();
});

it("withdraws the reflection address while typing and restores only the acknowledged revision",async()=>{
 const publish=vi.fn();
 vi.mocked(readSessionReview).mockResolvedValue({world_id:"elderwyld",run_id:"run-a",review:ended,source_changed:false});
 vi.mocked(saveSessionReview).mockResolvedValue({...ended,revision:2,final_thoughts:"Private change"});
 mount(false,undefined,publish);
 const box=await screen.findByLabelText("Final thoughts and recollections");
 const pin=(review_revision:number)=>({worldId:"elderwyld",runId:"run-a",pin:{field:"closing_reflections",review_revision}});
 expect(publish).toHaveBeenLastCalledWith(pin(1));
 fireEvent.change(box,{target:{value:"Private change"}});
 expect(publish).toHaveBeenLastCalledWith(null);
 await waitFor(()=>expect(publish).toHaveBeenLastCalledWith(pin(2)),{timeout:3000});
 expect(JSON.stringify(publish.mock.calls)).not.toContain("Private change");
});

function receipt(turn:string,undone=false,run="run-a") {
 act(()=>observeDocumentReceipt({world:"elderwyld",documentId:playFieldKey(run,"closing_reflections"),turn,undone}));
}
function savedThoughts(revision:number,final_thoughts:string){
 return {world_id:"elderwyld",run_id:"run-a",review:{...ended,revision,final_thoughts},source_changed:false};
}

it("repins consecutive saved edits and Undo without reloading the review",async()=>{
 const publish=vi.fn();
 const get=vi.mocked(readSessionReview);
 get.mockResolvedValueOnce(savedThoughts(1,"First"));
 mount(false,undefined,publish);
 const box=await screen.findByLabelText("Final thoughts and recollections");
 receipt("other",false,"elsewhere");
 expect(get).toHaveBeenCalledTimes(1);
 for(const [id,undo,revision,value] of [["a",false,2,"Second"],["b",false,3,"Third"],["b",true,4,"Second"],["a",true,5,"First"]] as const){
  get.mockResolvedValueOnce(savedThoughts(revision,value));
  receipt(id,undo);
  expect(publish).toHaveBeenLastCalledWith(null);
  await waitFor(()=>expect(box).toHaveValue(value));
  expect(publish).toHaveBeenLastCalledWith(expect.objectContaining({pin:{field:"closing_reflections",review_revision:revision}}));
 }
 expect(saveSessionReview).not.toHaveBeenCalled();
});

it("ignores late reflection reads after Undo or local typing",async()=>{
 const publish=vi.fn();
 const get=vi.mocked(readSessionReview);
 get.mockResolvedValueOnce(savedThoughts(1,"First"));
 mount(false,undefined,publish);
 const box=await screen.findByLabelText("Final thoughts and recollections");
 let finish!:(value:ReturnType<typeof savedThoughts>)=>void;
 get.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
 receipt("a");
 get.mockResolvedValueOnce(savedThoughts(3,"Restored"));
 receipt("a",true);
 await waitFor(()=>expect(box).toHaveValue("Restored"));
 await act(async()=>finish(savedThoughts(2,"Late")));
 expect(box).toHaveValue("Restored");
 get.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
 receipt("b");
 fireEvent.change(box,{target:{value:"Still writing"}});
 await act(async()=>finish(savedThoughts(4,"Remote")));
 expect(box).toHaveValue("Still writing");
 expect(publish).toHaveBeenLastCalledWith(null);
 expect(saveSessionReview).not.toHaveBeenCalled();
});

it("does not restore a reverted local edit over a newer saved reflection after reload",async()=>{
 const get=vi.mocked(readSessionReview);
 get.mockResolvedValueOnce(savedThoughts(1,"First")).mockResolvedValue(savedThoughts(2,"Second"));
 const view=mount();
 const box=await screen.findByLabelText("Final thoughts and recollections");
 fireEvent.change(box,{target:{value:"Temporary"}});
 fireEvent.change(box,{target:{value:"First"}});
 receipt("a");
 await waitFor(()=>expect(box).toHaveValue("Second"));
 view.unmount();
 mount();
 expect(await screen.findByLabelText("Final thoughts and recollections")).toHaveValue("Second");
 expect(screen.queryByRole("alert")).toBeNull();
 expect(saveSessionReview).not.toHaveBeenCalled();
});
