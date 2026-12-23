import {afterEach, expect, it, vi} from "vitest";
import {observeDocumentReceipt, watchDocumentReceipts} from "./documentReceipt";

afterEach(() => vi.unstubAllGlobals());

it("delivers only revision hints across tabs and ignores duplicate or late changes", async ({onTestFinished}) => {
  const channels = new Set<Channel>();
  class Channel {
    constructor(readonly name:string) { channels.add(this); }
    onmessage?: (event:{data:unknown})=>void;
    postMessage(data:unknown) {
      expect(Object.keys(data as object).sort()).toEqual(["turn","undone"]);
      for (const other of channels) if (other !== this && other.name === this.name) other.onmessage?.({data});
    }
    close() { channels.delete(this); }
  }
  vi.stubGlobal("BroadcastChannel",Channel);
  vi.resetModules();
  const tab = await import("./documentReceipt");
  const refresh = vi.fn(), other = vi.fn();
  const stop = tab.watchDocumentReceipts("world","page",refresh);
  onTestFinished(stop);
  onTestFinished(tab.watchDocumentReceipts("other","page",other));
  onTestFinished(tab.watchDocumentReceipts("world","other",other));
  const notice = {world:"world",documentId:"page",turn:"turn",undone:false};
  for (const channel of channels) channel.onmessage?.({data:{turn:"turn",undone:"false"}});
  expect(refresh).not.toHaveBeenCalled();
  for (const undone of [false,false,true,true,false]) observeDocumentReceipt({...notice,undone});
  expect(refresh).toHaveBeenCalledTimes(2);
  expect(refresh).toHaveBeenCalledWith("world","page");
  stop();
  observeDocumentReceipt({...notice,turn:"later"});
  expect(refresh).toHaveBeenCalledTimes(2);
  expect(other).not.toHaveBeenCalled();
  expect(channels.size).toBe(2);
});

it("keeps local delivery if channels are unavailable", ({onTestFinished}) => {
  vi.stubGlobal("BroadcastChannel",undefined);
  const refresh = vi.fn();
  onTestFinished(watchDocumentReceipts("world","page",refresh));
  observeDocumentReceipt({world:"world",documentId:"page",turn:"turn",undone:true});
  expect(refresh).toHaveBeenCalledOnce();
});
