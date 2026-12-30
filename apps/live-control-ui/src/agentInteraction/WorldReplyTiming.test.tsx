import {WorldTimingDetails} from "./WorldReplyTrace";
import {act, cleanup, render, screen} from "@testing-library/react";
import {afterEach, expect, it, vi} from "vitest";
import {WorldReplyBody} from "./WorldReplyBody";
import {WorldReplyTiming} from "./worldReplyTiming";

afterEach(()=>{
  cleanup();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

function fixture() {
  vi.useFakeTimers();
  const timing=new WorldReplyTiming();
  vi.spyOn(Element.prototype,"getBoundingClientRect").mockReturnValue(new DOMRect(0,0,200,100));
  const rects=vi.fn(()=>[new DOMRect(1,1,50,20)]);
  const create=document.createRange.bind(document);
  vi.spyOn(document,"createRange").mockImplementation(()=>Object.assign(create(),{getClientRects:rects}));
  const row=(text:string,completed=false,visible=true)=>
    <div className="world-conversation-history">
      <WorldReplyBody content={text} timing={timing} completed={completed} visible={visible}>{text}</WorldReplyBody>
    </div>;
  return {timing,row,rects};
}

it("keeps the first visible frame across deltas and times the saved frame separately",()=>{
  const {timing,row,rects}=fixture();
  const view=render(row(" "));
  vi.advanceTimersByTime(16);
  expect(rects).not.toHaveBeenCalled();
  view.rerender(row("Hello"));
  vi.advanceTimersByTime(8);
  view.rerender(row("Hello again"));
  vi.advanceTimersByTime(8);
  expect(timing.elapsed).toEqual({first:32});
  view.rerender(row("Hello again",true));
  vi.advanceTimersByTime(16);
  expect(timing.elapsed).toEqual({first:32,saved:48});
});

it("ignores offscreen, hidden and unmounted bodies and allows a saved-only answer",()=>{
  const {timing,row,rects}=fixture();
  rects.mockReturnValueOnce([new DOMRect(0,200,100,30)]);
  const view=render(row("Offscreen"));
  vi.advanceTimersByTime(16);
  view.rerender(row("Hidden",false,false));
  vi.advanceTimersByTime(16);
  view.rerender(row("Removed"));
  view.unmount();
  vi.advanceTimersByTime(16);
  expect(timing.elapsed).toEqual({});
  render(row("Final",true));
  vi.advanceTimersByTime(16);
  expect(timing.elapsed).toEqual({first:64,saved:64});
});

it("does not attribute later scrolling or unrelated renders to delivery",()=>{
  const {timing,row,rects}=fixture();
  rects.mockReturnValueOnce([new DOMRect(0,200,100,30)]);
  const view=render(row("Final",true));
  vi.advanceTimersByTime(16);
  view.rerender(row("Final",true));
  vi.advanceTimersByTime(16);
  expect(rects).toHaveBeenCalledTimes(1);
  expect(timing.elapsed).toEqual({});
});

it("refreshes an open Inspector when a render mark arrives",()=>{
  const timing=new WorldReplyTiming();
  render(<WorldTimingDetails timing={timing}/>);
  const value=screen.getByText("Saved reply rendered").nextElementSibling;
  expect(value).toHaveTextContent("Unobserved");
  act(()=>timing.mark("saved"));
  expect(value).toHaveTextContent(/ms/);
});

it("discards a suspended frame and skips replies arriving in the background",()=>{
  const {timing,row,rects}=fixture();
  const hidden=vi.spyOn(document,"hidden","get").mockReturnValue(false);
  const view=render(row("Starting"));
  hidden.mockReturnValue(true);
  document.dispatchEvent(new Event("visibilitychange"));
  hidden.mockReturnValue(false);
  vi.advanceTimersByTime(16);
  hidden.mockReturnValue(true);
  view.rerender(row("Saved",true));
  hidden.mockReturnValue(false);
  vi.advanceTimersByTime(16);
  expect(rects).not.toHaveBeenCalled();
  expect(timing.elapsed).toEqual({});
});
