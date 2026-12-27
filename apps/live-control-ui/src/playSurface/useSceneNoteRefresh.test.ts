import {act,renderHook,waitFor} from "@testing-library/react";
import {it,expect,vi} from "vitest";
import {getWorldPlayRun} from "../api/liveApi";
import type {WorldPlayRunRecordV2} from "../api/types";
import {observeDocumentReceipt,playFieldKey} from "../agentInteraction/documentReceipt";
import {useSceneNoteRefresh} from "./useSceneNoteRefresh";

vi.mock("../api/liveApi",()=>({getWorldPlayRun:vi.fn()}));
function run(revision:number,note:string){
  return {run_id:"r",world_id:"w",run_revision:revision,
    progress:{notes_by_element_id:{scene:note}}} as unknown as WorldPlayRunRecordV2;
}
function notify(undone=false,world="w"){
  act(()=>observeDocumentReceipt({world,documentId:playFieldKey("r","scene_note"),turn:"t",undone}));
}
it("defers during a draft, then adopts the edit and Undo from the server",async()=>{
  const onRun=vi.fn();
  const read=vi.mocked(getWorldPlayRun).mockReset().mockResolvedValueOnce(run(2,"new")).mockResolvedValueOnce(run(3,"old"));
  const view=renderHook(binding=>useSceneNoteRefresh("w","r",binding,false),
    {initialProps:{run:run(1,"old"),blocked:true,onHeld:vi.fn(),onRun}});
  notify(false,"other");
  expect(view.result.current).toBeNull();
  notify();
  expect(read).not.toHaveBeenCalled();
  view.rerender({run:run(1,"old"),blocked:false,onHeld:vi.fn(),onRun});
  await waitFor(()=>expect(onRun).toHaveBeenCalledWith(run(2,"new")));
  view.rerender({run:run(2,"new"),blocked:false,onHeld:vi.fn(),onRun});
  notify(true);
  await waitFor(()=>expect(onRun).toHaveBeenLastCalledWith(run(3,"old")));
  expect(read).toHaveBeenCalledTimes(2);
});
it("drops late reads and requires reopening for other session changes",async()=>{
  let resolve!:(value:WorldPlayRunRecordV2)=>void;
  vi.mocked(getWorldPlayRun).mockReset().mockReturnValueOnce(new Promise(done=>{resolve=done;}))
    .mockResolvedValueOnce({...run(3,"old"),playable_revision:9});
  const binding={run:run(1,"old"),blocked:false,onRun:vi.fn(),onHeld:vi.fn()};
  const view=renderHook(()=>useSceneNoteRefresh("w","r",binding,false));
  notify();
  notify(true);
  await waitFor(()=>expect(view.result.current?.failed).toBe(true));
  await act(async()=>resolve(run(2,"new")));
  expect(binding.onRun).not.toHaveBeenCalled();
});

it("keeps a settled Run on history replay, but refreshes a later receipt and Undo",async()=>{
  const read=vi.mocked(getWorldPlayRun).mockReset().mockResolvedValueOnce(run(3,"new")).mockResolvedValueOnce(run(4,"old"));
  const binding={run:run(2,"old"),blocked:false,onRun:vi.fn(),onHeld:vi.fn()};
  const view=renderHook(b=>useSceneNoteRefresh("w","r",b,false),{initialProps:binding});
  const receipt={world:"w",documentId:playFieldKey("r","scene_note"),turn:"old",undone:false,runRevision:2};
  act(()=>{
    observeDocumentReceipt({...receipt,turn:"earlier",runRevision:1});
    observeDocumentReceipt(receipt);
  });
  expect(view.result.current).toBeNull();
  expect(read).not.toHaveBeenCalled();
  act(()=>observeDocumentReceipt({...receipt,turn:"later",runRevision:3}));
  await waitFor(()=>expect(binding.onRun).toHaveBeenCalledWith(run(3,"new")));
  view.rerender({...binding,run:run(3,"new")});
  act(()=>observeDocumentReceipt({...receipt,turn:"history",runRevision:3}));
  expect(read).toHaveBeenCalledTimes(1);
  act(()=>observeDocumentReceipt({...receipt,turn:"later",runRevision:3,undone:true}));
  await waitFor(()=>expect(binding.onRun).toHaveBeenLastCalledWith(run(4,"old")));
});
