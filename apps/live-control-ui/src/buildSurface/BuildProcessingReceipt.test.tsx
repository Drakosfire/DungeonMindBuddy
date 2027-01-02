import {act, cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, beforeEach, expect, it, vi} from "vitest";
import {setNativeGraphAccessToken} from "../api/liveTransport";
import {assertExactRunHandoff, parseGraphReviewRunHandoff} from "../planSurface/graphReviewWorkbench/graphReviewRunSelection";
import {ProcessingReceipt, ReceiptMenu, receiptSummary} from "./BuildProcessingReceipt";
import {useDocumentReceipts} from "./useDocumentReceipts";

const worldId = "north";
const documentId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const digest = "a".repeat(64);
const props = {worldId, documentId, digest, revision: 2, dirty: false};
const current = {
  state: "partial", revision: 2, content_sha256: digest, session: 31, source: "requested",
  publication: "partial", extraction: "reviewable", updated_at: "2026-12-15T05:00Z", support: "supported",
  run_id: "sample", source_artifact_id: "source:sample", campaign_id: "winter",
  counts: {created: 1, held: 2, rejected: 3, unknown: 0, changed: 0, unchanged: 0},
};
const data = {world_id: worldId, document_id: documentId, content_sha256: digest, revision: 2,
  blockers: [], state: "partial", current, history: []};
const queued = {...data, state: "queued", current: {...current, state: "queued", extraction: "unknown",
  support: "unknown", publication: "unknown", run_id: null, source_artifact_id: null,
  counts: {...current.counts, created: 0, held: 0, rejected: 0}}};
const tick = (ms = 0) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });
const start = () => vi.spyOn(globalThis, "fetch");

beforeEach(() => {
  vi.useFakeTimers();
  setNativeGraphAccessToken("synthetic");
});
afterEach(() => {cleanup(); setNativeGraphAccessToken(null); vi.useRealTimers(); vi.restoreAllMocks();});

it("authenticates passive reads, backs off while active, then stops with an exact evidence link", async () => {
  const fetch = start().mockResolvedValueOnce(Response.json(queued)).mockResolvedValueOnce(Response.json(queued))
    .mockResolvedValueOnce(Response.json(data));
  render(<ProcessingReceipt {...props} />);
  await tick();
  expect(screen.getByRole("status")).toHaveTextContent("Queued");
  expect(screen.queryByText(/Publication unconfirmed/)).toBeNull();
  await tick(4499);
  expect(fetch).toHaveBeenCalledTimes(2);
  await tick(1);
  expect(screen.getByRole("status")).toHaveTextContent("1 new · 2 held for review · 3 rejected");
  const link = screen.getByRole("link") as HTMLAnchorElement;
  expect(link.pathname).toBe("/ingest");
  const exact = parseGraphReviewRunHandoff(link.search)!;
  expect(assertExactRunHandoff(exact)).toEqual([]);
  expect(exact).toMatchObject({extractionRunId: current.run_id, sourceArtifactId: current.source_artifact_id});
  await tick(90000);
  expect(fetch).toHaveBeenCalledTimes(3);
  for (const [path, init] of fetch.mock.calls) {
    expect(path).toBe(`/api/live/graph-preview/document-receipts?document_id=${documentId}&managed_world_id=north`);
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer synthetic");
    expect(init?.method ?? "GET").toBe("GET");
  }
});

it("rejects stale crossings even when the transport ignores cancellation", async () => {
  let resolve!: (r: Response) => void;
  const fetch = start().mockImplementationOnce(() => new Promise(done => { resolve = done; }))
    .mockResolvedValueOnce(Response.json({...queued, world_id: "south"}));
  const view = render(<ProcessingReceipt {...props} />);
  await tick();
  view.rerender(<ProcessingReceipt {...props} worldId="south" />);
  await tick();
  expect(fetch.mock.calls[0][1]?.signal?.aborted).toBe(true);
  resolve(Response.json(data));
  await tick();
  expect(screen.getByRole("status")).toHaveTextContent("Queued");
  expect(screen.queryByRole("link")).toBeNull();
});

it("keeps last confirmation over malformed responses, reacts to focus and reconnect and clears on denial", async () => {
  const fetch = start().mockResolvedValueOnce(Response.json(data))
    .mockResolvedValueOnce(new Response("<html>secret</html>", {status:502}))
    .mockResolvedValueOnce(Response.json({...data, current:{...current, counts:{held:-2}}}))
    .mockResolvedValueOnce(new Response("private", {status:403}));
  render(<ProcessingReceipt {...props} dirty />);
  await tick();
  expect(screen.getByRole("status")).toHaveTextContent("Saved version");
  for (const event of ["focus","online"]) {
    window.dispatchEvent(new Event(event));
    await tick();
    expect(screen.getByRole("status")).toHaveTextContent("Last confirmed");
    expect(screen.getByRole("link")).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent("secret");
  }
  const announce = (id: string) => window.dispatchEvent(new CustomEvent("dmb:build-processing-changed",
    {detail:{documentId:id, worldId}}));
  announce("other");
  expect(fetch).toHaveBeenCalledTimes(3);
  announce(documentId);
  await tick();
  expect(screen.getByRole("status")).toHaveTextContent("Check access");
  expect(screen.queryByRole("link")).toBeNull();
  expect(document.body).not.toHaveTextContent("private");
});

it("keeps legacy history distinct when no operation owns this revision", async () => {
  start().mockResolvedValueOnce(Response.json({...data, current:null, state:"newer", history:[
    {...current, source:"manual", counts:null, state:"reviewable", publication:"unknown", support:"unknown"},
    {...current, source:"automatic", support:"unsupported"},
  ]}));
  render(<ProcessingReceipt {...props} />);
  await tick();
  expect(screen.getByRole("status")).toHaveTextContent("changed since processing");
  expect(document.body).toHaveTextContent("Automatic");
  expect(document.body).toHaveTextContent("Manual");
  expect(document.body).toHaveTextContent("no longer supports");
});

it("keeps deferred work live and drops evidence during a 409 revision race before recovering", async () => {
  const complete = {...current, state: "completed", publication: "published", refresh_pending: false,
    counts: {...current.counts, held: 0, rejected: 0}};
  const fetch = start()
    .mockResolvedValueOnce(Response.json({...data, current: {...current, refresh_pending: true}}))
    .mockResolvedValueOnce(new Response("private", {status: 409}))
    .mockResolvedValueOnce(Response.json({...data, state: "completed", current: complete}));
  render(<ProcessingReceipt {...props} />);
  await tick();
  expect(screen.getByRole("link")).toBeInTheDocument();
  await tick(1500);
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.getByRole("status")).toHaveTextContent("Waiting to confirm");
  await tick(3000);
  expect(screen.getByRole("status")).toHaveTextContent("Processed");
  expect(screen.getByRole("link")).toBeInTheDocument();
  await tick(60000);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("stops polling a persistent receipt conflict and allows an explicit read-only retry", async () => {
  const fetch = start().mockImplementation(async () => new Response("private conflict detail", {status: 409}))
    .mockResolvedValueOnce(Response.json({...data, current: {...current, refresh_pending: true}}));
  render(<ProcessingReceipt {...props} />);
  await tick();
  expect(screen.getByRole("link")).toBeInTheDocument();

  await tick(1500);
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.getByRole("status")).toHaveTextContent("Waiting to confirm");
  await tick(3000 + 6000);
  expect(fetch).toHaveBeenCalledTimes(4);
  expect(screen.getByRole("status")).toHaveTextContent("Processing status could not be confirmed");
  await tick(120000);
  expect(fetch).toHaveBeenCalledTimes(4);

  fetch.mockResolvedValueOnce(Response.json(data));
  fireEvent.click(screen.getByRole("button", {name: "Check again"}));
  await tick();
  expect(fetch).toHaveBeenCalledTimes(5);
  expect(fetch.mock.calls[4][1]?.method ?? "GET").toBe("GET");
  expect(screen.getByRole("link")).toBeInTheDocument();
  expect(screen.queryByRole("button", {name: "Check again"})).toBeNull();
  await tick(60000);
  expect(fetch).toHaveBeenCalledTimes(5);
});

it("bounds conflicts across partial outcome and full Graph support reads", async () => {
  const settled = {...data, current: {...current, support: "unknown", graph_check_pending: true}};
  const fetch = start().mockImplementation(async (_url, init) => {
    if (new Headers(init?.headers).get("X-Build-Receipt") === "outcome") return Response.json(settled);
    return new Response("conflict", {status: 409});
  });
  render(<ProcessingReceipt {...props} />);
  await tick(120000);

  expect(fetch).toHaveBeenCalledTimes(6);
  expect(screen.getByRole("status")).toHaveTextContent("Processing status could not be confirmed");
  expect(screen.queryByRole("link")).toBeNull();
});

it("keeps reservation checks after a user retries a receipt conflict", async () => {
  const ready = {...data, state: "ready", current: null};
  const fetch = start().mockImplementation(async () => new Response("conflict", {status: 409}))
    .mockResolvedValueOnce(Response.json(ready));
  render(<ProcessingReceipt {...props} />);
  await tick();
  window.dispatchEvent(new CustomEvent("dmb:build-processing-changed", {detail: {
    worldId: props.worldId, documentId: props.documentId, revision: props.revision,
  }}));
  await tick(4500);
  expect(fetch).toHaveBeenCalledTimes(4);

  fetch.mockResolvedValueOnce(Response.json(ready)).mockResolvedValueOnce(Response.json(data));
  fireEvent.click(screen.getByRole("button", {name: "Check again"}));
  await tick(1500);
  expect(fetch).toHaveBeenCalledTimes(6);
  expect(screen.getByRole("link")).toBeInTheDocument();
});

it("keeps publication out of pending automatic extraction retries until a successful attempt", async () => {
  const retry = {...queued.current, source: "automatic", extraction: "failed", state: "reconciling",
    run_id: "failed-attempt", source_artifact_id: "source:first", refresh_pending: true};
  start().mockResolvedValueOnce(Response.json({...queued, state: retry.state, current: retry}))
    .mockResolvedValueOnce(Response.json(data));
  render(<ProcessingReceipt {...props} />);
  await tick();
  expect(screen.getByRole("status")).toHaveTextContent("Checking processing status");
  expect(document.body).not.toHaveTextContent(/publication/i);
  expect(screen.queryByRole("link")).toBeNull();
  await tick(1500);
  expect(screen.getByRole("status")).toHaveTextContent("Extraction complete");
  expect(screen.getByRole("link")).toBeInTheDocument();
});

it("keeps the known outcome visible while a refresh is pending", () => {
  expect(receiptSummary({key:"test"})).toBe("Checking…");
  for (const [state, label] of [
    ["queued", "Queued"], ["processing", "Processing…"], ["partial", "Needs review"],
    ["interrupted", "Interrupted"], ["reconciling", "Confirming changes…"],
    ["unknown", "Unconfirmed"], ["failed", "Processing failed"],
  ] as const) {
    const item = {...current, source:"requested" as const, support:"supported" as const, state};
    for (const refresh_pending of [true, false]) {
      const result = {key:"test", data:{...data, state, current:{...item, refresh_pending}}};
      expect(receiptSummary(result)).toBe(label);
      if (state === "reconciling") {
        const pending = {...result.data.current, extraction:"unknown", publication:"unknown"};
        expect(receiptSummary({...result, data:{...result.data, current:pending}})).toBe("Confirming status…");
      }
    }
  }
});

it("distinguishes a pending partial result from settled review and stops polling", async () => {
  const fetch = start()
    .mockResolvedValueOnce(Response.json({...data, current:{...current, refresh_pending:true, attempt_state:"publishing"}}))
    .mockResolvedValueOnce(Response.json({...data, current:{...current, refresh_pending:false, attempt_state:"finished"}}));
  render(<ProcessingReceipt {...props} />);
  await tick();
  const status = screen.getByRole("status");
  expect(status).toHaveTextContent("Waiting for processing to finish");
  expect(status).not.toHaveTextContent("Processing finished");
  await tick(1500);
  expect(status).toHaveTextContent("Processed");
  expect(status).toHaveTextContent("Processing finished");
  expect(status).toHaveTextContent("2 held for review");
  await tick(60000);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("keeps requested active snapshots responsive, throttles long jobs and stops for holds",async()=>{
  const active={...queued,current:{...queued.current,refresh_pending:true}};
  let settled=false;
  const fetch=start().mockImplementation(async()=>Response.json(settled?data:active));
  render(<ProcessingReceipt {...props}/>);
  await tick();
  await tick(60000);
  expect(fetch).toHaveBeenCalledTimes(41);
  await tick(4999);
  expect(fetch).toHaveBeenCalledTimes(41);
  settled=true;
  await tick(1);
  await tick(60000);
  expect(fetch).toHaveBeenCalledTimes(42);
});

it("backs off after transport errors even for a previously active request",async()=>{
  const active={...queued,current:{...queued.current,refresh_pending:true}};
  const fetch=start().mockResolvedValueOnce(Response.json(active))
    .mockImplementation(async()=>new Response("gateway",{status:503}));
  render(<ProcessingReceipt {...props}/>);
  await tick();
  await tick(4499);
  expect(fetch).toHaveBeenCalledTimes(2);
  await tick(1);
  await tick(5999);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("backs off in a hidden tab and resumes on focus",async()=>{
  const visibility=vi.spyOn(document,"visibilityState","get").mockReturnValue("hidden");
  const active={...queued,current:{...queued.current,refresh_pending:true}};
  const fetch=start().mockImplementation(async()=>Response.json(active));
  render(<ProcessingReceipt {...props}/>);
  await tick();
  await tick(4499);
  expect(fetch).toHaveBeenCalledTimes(2);
  visibility.mockReturnValue("visible");
  window.dispatchEvent(new Event("focus"));
  await tick();
  expect(fetch).toHaveBeenCalledTimes(3);
  await tick(1500);
  expect(fetch).toHaveBeenCalledTimes(4);
});

it("polls saved outcomes until settlement, then checks current Graph support once",async()=>{
  let finish!: (response:Response)=>void;
  const saved = {...current,support:"unknown",graph_check_pending:true};
  const fetch=start()
    .mockResolvedValueOnce(Response.json({...data,current:{...saved,refresh_pending:true}}))
    .mockResolvedValueOnce(Response.json({...data,current:{...saved,refresh_pending:false}}))
    .mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
  render(<ProcessingReceipt {...props}/>);
  await tick(1499);
  expect(fetch).toHaveBeenCalledTimes(1);
  await tick(2);
  expect(screen.getByRole("status")).toHaveTextContent("1 new");
  expect(screen.queryByText(/Confirmed in the current Graph/)).toBeNull();
  expect(fetch).toHaveBeenCalledTimes(3);
  for (const [,init] of fetch.mock.calls.slice(0,2)) {
    expect(new Headers(init?.headers).get("X-Build-Receipt")).toBe("outcome");
  }
  expect(new Headers(fetch.mock.calls[2][1]?.headers).has("X-Build-Receipt")).toBe(false);
  finish(Response.json(data));
  await tick(60000);
  expect(screen.getByRole("status")).toHaveTextContent("Confirmed in the current Graph");
  expect(fetch).toHaveBeenCalledTimes(3);
});

function CompactReceipt({worldId = props.worldId}: {worldId?: string}) {
  const result = useDocumentReceipts(worldId, documentId, props.revision, digest, true);
  return <ReceiptMenu {...props} worldId={worldId} result={result}/>;
}

it("shows the settled compact status and opens live Graph support only with details", async () => {
  const pending = {...current, support:"unknown", graph_check_pending:true};
  const fetch = start()
    .mockResolvedValueOnce(Response.json({...data, current:{...pending, refresh_pending:true}}))
    .mockResolvedValueOnce(Response.json({...data, current:{...pending, refresh_pending:false}}))
    .mockResolvedValueOnce(Response.json(data));
  render(<CompactReceipt/>);
  await tick(60000);
  const trigger = screen.getByRole("button", {name:"Needs review"});
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(fetch.mock.calls.slice(0, 2).map(([, init]) => new Headers(init?.headers).get("X-Build-Receipt")))
    .toEqual(["outcome", "outcome"]);
  fireEvent.click(trigger);
  await tick();
  expect(fetch).toHaveBeenCalledTimes(3);
  expect(new Headers(fetch.mock.calls[2][1]?.headers).has("X-Build-Receipt")).toBe(false);
  expect(screen.getByRole("dialog", {name:"Processing details"})).toHaveTextContent("Confirmed in the current Graph");
});

it("recovers a full-read conflict even when compact details close before the retry", async () => {
  const pending = {...data, current:{...current, support:"unknown", graph_check_pending:true}};
  const fetch = start()
    .mockResolvedValueOnce(Response.json(pending))
    .mockResolvedValueOnce(new Response(null, {status:409}))
    .mockResolvedValueOnce(Response.json(pending))
    .mockResolvedValueOnce(Response.json(data));
  render(<CompactReceipt/>);
  await tick();
  fireEvent.click(screen.getByRole("button", {name:"Needs review"}));
  await tick();
  expect(screen.getByRole("dialog", {name:"Processing details"})).toHaveTextContent("Waiting to confirm");
  fireEvent.keyDown(document, {key:"Escape"});
  expect(screen.queryByRole("dialog", {name:"Processing details"})).toBeNull();
  await tick(1501);
  expect(fetch).toHaveBeenCalledTimes(4);
  expect(new Headers(fetch.mock.calls[3][1]?.headers).has("X-Build-Receipt")).toBe(false);
  expect(screen.getByRole("button", {name:"Needs review"})).toBeInTheDocument();
});

it("keeps an inspected receipt on the current World when an old Graph check finishes late", async () => {
  let finish!: (response: Response) => void;
  const pending = {...data, current:{...current, support:"unknown", graph_check_pending:true}};
  const fetch = start().mockResolvedValueOnce(Response.json(pending))
    .mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }))
    .mockResolvedValueOnce(Response.json({...pending, world_id:"south"}))
    .mockResolvedValueOnce(new Response(null, {status:403}));
  const view = render(<CompactReceipt/>);
  await tick();
  fireEvent.click(screen.getByRole("button", {name:"Needs review"}));
  await tick();
  view.rerender(<CompactReceipt worldId="south"/>);
  await tick(1);
  expect(fetch).toHaveBeenCalledTimes(4);
  expect(fetch.mock.calls[1][1]?.signal?.aborted).toBe(true);
  finish(Response.json(data));
  await tick();
  expect(screen.getByRole("dialog", {name:"Processing details"})).toHaveTextContent("Check access");
  expect(screen.queryByText("Confirmed in the current Graph.")).toBeNull();
});

it("retries current Graph support after a failed check on the normal backoff",async()=>{
  const settled = {...data,current:{...current,support:"unknown",graph_check_pending:true}};
  const fetch = start()
    .mockResolvedValueOnce(Response.json(settled))
    .mockResolvedValueOnce(new Response("unavailable",{status:503}))
    .mockResolvedValueOnce(Response.json(settled))
    .mockResolvedValueOnce(Response.json(data));
  render(<ProcessingReceipt {...props}/>);
  await tick(1);
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(screen.getByRole("status")).toHaveTextContent("Last confirmed result");
  await tick(1498);
  expect(fetch).toHaveBeenCalledTimes(2);
  await tick(2);
  expect(screen.getByRole("status")).toHaveTextContent("Confirmed in the current Graph");
  await tick(60000);
  expect(fetch).toHaveBeenCalledTimes(4);
});


it("keeps processing details available from the compact page-changed control", () => {
  const mismatch = { key: "fixture", data: { ...data, revision: 1, current: null } } as Parameters<typeof ReceiptMenu>[0]["result"];
  render(<ReceiptMenu {...props} label="Page changed" compactTrigger result={mismatch} />);
  const trigger = screen.getByRole("button", {name: "Page changed"});
  expect(trigger.closest(".build-receipt-menu")).toHaveClass("build-receipt-menu--compact");
  fireEvent.click(trigger);
  expect(screen.getByRole("dialog", {name: "Processing details"}))
    .toHaveTextContent("Saved version differs from this page. Check your changes.");
  fireEvent.keyDown(document, {key: "Escape"});
  expect(screen.queryByRole("dialog", {name: "Processing details"})).toBeNull();
});
