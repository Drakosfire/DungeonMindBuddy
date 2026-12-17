import {act, cleanup, fireEvent, render, screen, waitFor} from "@testing-library/react";
import {afterEach, beforeEach, expect, it, vi} from "vitest";
import {setNativeGraphAccessToken} from "../api/liveTransport";
import {readFindings, readMentions} from "../api/documentFindings";
import type {DocumentReceipts, Receipt} from "../api/documentReceipts";
import * as canvas from "../markdownCanvas/MarkdownCanvasSession";
import {ReceiptMenu} from "./BuildProcessingReceipt";
import {passageRanges} from "./RecapPassages";

const worldId="north", documentId="11111111-1111-4111-8111-111111111111", revision=3, digest="a".repeat(64);
const basis={worldId,documentId,revision,digest};
const scope={...basis,operation:"22222222-2222-4222-8222-222222222222",
  run:"33333333-3333-4333-8333-333333333333",source:"source",session:31};
const prior="/build?world=north&documentId=44444444-4444-4444-8444-444444444444&campaign=north";
const key="b".repeat(64);
const quote="Bridge", source="Café Bridge";
const item={key,label:"Bridge",kind:"node" as const,disposition:"held" as const,quote,start_byte:6,end_byte:12};
const envelope={version:1,operation_id:scope.operation,revision,run_id:scope.run,source_artifact_id:scope.source,content_sha256:digest};
const findings={...envelope,findings:[item]};
const earlier={...envelope,finding_key:key,history:[{session:29,quote:"Across the river.",href:prior}]};
const at="2026-12-17T16:00:00Z";
function view(state:Receipt["state"], dirty=false,checking=false) {
  const settled = state==="partial";
  const current:Receipt={...envelope,state,source:"requested",session:31,campaign_id:"winter",updated_at:at,
    ...(checking ? {graph_check_pending:true} : {}),support:settled && !checking?"supported":"unknown",publication:settled?"partial":"unknown",extraction:"reviewable",
    progress:{version:1,scheduled_at:at,completed_at:settled?"2026-12-17T16:00:10Z":null},
    attempt_state:settled?"finished":"publishing",refresh_pending:!settled,
    counts:{created:1,changed:0,held:1,rejected:0,unknown:0,unchanged:0}};
  const data:DocumentReceipts={world_id:worldId,document_id:documentId,revision,content_sha256:digest,
    current,state,history:[],blockers:[]};
  return <ReceiptMenu {...basis} readingDocumentId={documentId} dirty={dirty} result={{key:"test",data}}/>;
}
beforeEach(()=>{
  setNativeGraphAccessToken("synthetic");
  vi.spyOn(canvas,"useMarkdownCanvasSession").mockReturnValue({editor:null,
    snapshot:{committed_markdown:source,committed_content_sha256:digest}} as unknown as canvas.MarkdownCanvasSessionValue);
});
afterEach(()=>{cleanup();setNativeGraphAccessToken(null);vi.restoreAllMocks();});

it("keeps the panel and selection across settlement and loads earlier mentions only on demand",async()=>{
  const fetch=vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(Response.json(findings))
    .mockResolvedValueOnce(Response.json(findings)).mockResolvedValueOnce(Response.json(earlier));
  const app=render(view("reconciling"));
  expect(fetch).not.toHaveBeenCalled();
  const trigger=screen.getByRole("button",{name:"Publishing…"});
  fireEvent.click(trigger);
  const panel=screen.getByTestId("build-memory");
  const pending=await screen.findByTestId("build-finding");
  expect(pending).toHaveAttribute("data-disposition","provisional");
  fireEvent.click(pending);
  expect(screen.getByTestId("build-finding-quote")).toHaveTextContent(quote);
  app.rerender(view("partial"));
  expect(screen.getByTestId("build-memory")).toBe(panel);
  expect(trigger).toHaveAccessibleName("Processed · 1 held");
  await waitFor(()=>expect(pending).toHaveAttribute("data-disposition","held"));
  expect(fetch).toHaveBeenCalledTimes(2);
  fireEvent.click(screen.getByTestId("build-history-open"));
  expect(await screen.findByRole("link",{name:/Session 29/})).toHaveAttribute("href",prior);
  expect(screen.getByRole("link",{name:/Review evidence/})).toHaveAttribute("href",expect.stringContaining(scope.run));
  expect(fetch).toHaveBeenCalledTimes(3);
  for (const [url,init] of fetch.mock.calls) {
    expect(String(url)).toContain("/document-findings?");
    expect(init?.method ?? "GET").toBe("GET");
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer synthetic");
  }
  fireEvent.keyDown(screen.getByTestId("build-history-open"),{key:"Escape"});
  expect(screen.queryByTestId("build-memory")).toBeNull();
  expect(trigger).toHaveFocus();
});

it("drops a delayed response on edit and never shows backend errors as evidence",async()=>{
  let answer!:(res:Response)=>void;
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementationOnce(()=>new Promise(resolve=>{answer=resolve;}))
    .mockResolvedValueOnce(new Response("<html>private</html>",{status:403}));
  const app=render(view("partial"));
  fireEvent.click(screen.getByTestId("build-receipt-button"));
  app.rerender(view("partial",true));
  expect(fetch.mock.calls[0][1]?.signal?.aborted).toBe(true);
  await act(async()=>answer(Response.json(findings)));
  expect(screen.queryByTestId("build-finding")).toBeNull();
  app.rerender(view("partial"));
  fireEvent.click(screen.getByTestId("build-receipt-button"));
  expect(await screen.findByText(/Passages couldn’t/)).toBeVisible();
  expect(document.body).not.toHaveTextContent("private");
});

it("rejects wrong run, UTF-8 offset, finding, future session and foreign history links",async()=>{
  const signal=new AbortController().signal;
  const fetch=vi.spyOn(globalThis,"fetch");
  for (const payload of [{...findings,run_id:"other"},{...findings,findings:[{...item,start_byte:5}]}]){
    fetch.mockResolvedValueOnce(Response.json(payload));
    await expect(readFindings(scope,source,signal)).rejects.toThrow();
  }
  for (const payload of [{...earlier,finding_key:"other"},
    {...earlier,history:[{...earlier.history[0],session:32}]},
    {...earlier,history:[{...earlier.history[0],href:prior.replace("north","south")}]}]){
    fetch.mockResolvedValueOnce(Response.json(payload));
    await expect(readMentions(scope,key,signal)).rejects.toThrow();
  }
});

it("maps verified repeated quotes without changing prose and skips ambiguous formatting",()=>{
  const root=document.createElement("div");
  root.innerHTML="<p>Bridge</p><p><strong>Br</strong>idge</p>";
  const html=root.innerHTML;
  const repeated={...item,start_byte:8,end_byte:14};
  expect(passageRanges(root,"Bridge\n\nBridge",[repeated]).get(key)?.startContainer.parentElement?.tagName).toBe("STRONG");
  expect(passageRanges(root,"Bridge\n\n**Br**idge",[item]).size).toBe(0);
  expect(root.innerHTML).toBe(html);
  root.innerHTML="<p><a href=\"Bridge\">map</a> and <strong>Br</strong>idge</p>";
  expect(passageRanges(root,"[map](Bridge) and **Br**idge",[item]).size).toBe(0);
});

it("keeps the current finding when history is absent and withdraws it on lost permission",async()=>{
  vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(Response.json(findings))
    .mockResolvedValueOnce(Response.json({...earlier,history:[]}))
    .mockResolvedValueOnce(new Response("",{status:403}));
  render(view("partial"));
  fireEvent.click(screen.getByTestId("build-receipt-button"));
  fireEvent.click(await screen.findByTestId("build-finding"));
  const history=screen.getByTestId("build-history-open");
  fireEvent.click(history);
  expect(await screen.findByText("No earlier mentions found.")).toBeVisible();
  expect(screen.getByTestId("build-finding-quote")).toHaveTextContent(quote);
  fireEvent.click(history);
  fireEvent.click(history);
  expect(await screen.findByRole("alert")).toHaveTextContent(/Check the current page/);
  expect(screen.queryByTestId("build-finding")).toBeNull();
  expect(screen.queryByRole("link")).toBeNull();
});

it("shows a verified empty recap without suggesting another command",async()=>{
  const fetch=vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(Response.json({...findings,findings:[]}));
  render(view("partial"));
  fireEvent.click(screen.getByTestId("build-receipt-button"));
  expect(await screen.findByText("No findings for this recap.")).toBeVisible();
  expect(screen.queryByRole("button",{name:"Process recap"})).toBeNull();
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("confirms current Graph support without remounting results or rereading passages",async()=>{
  const fetch=vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(Response.json(findings));
  const app=render(view("partial",false,true));
  fireEvent.click(screen.getByTestId("build-receipt-button"));
  fireEvent.click(await screen.findByTestId("build-finding"));
  const selected=screen.getByTestId("build-finding-quote");
  expect(screen.getByText("Checking current Graph…")).toBeVisible();
  app.rerender(view("partial"));
  expect(screen.getByText("Confirmed in the current Graph.")).toBeVisible();
  expect(screen.getByTestId("build-finding-quote")).toBe(selected);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it.each([403,404,409])("withdraws results on history %i until a fresh read succeeds",async status=>{
  let answer!:(res:Response)=>void;
  vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(Response.json(findings))
    .mockResolvedValueOnce(new Response("",{status}))
    .mockImplementationOnce(()=>new Promise(resolve=>{answer=resolve;}));
  render(view("partial"));
  const trigger=screen.getByTestId("build-receipt-button");
  fireEvent.click(trigger);
  fireEvent.click(await screen.findByTestId("build-finding"));
  fireEvent.click(screen.getByTestId("build-history-open"));
  await screen.findByRole("alert");
  expect(screen.queryByTestId("build-finding")).toBeNull();
  fireEvent.click(trigger);
  fireEvent.click(trigger);
  expect(trigger).toHaveAccessibleName("Check access");
  expect(screen.queryByRole("link")).toBeNull();
  expect(document.body).not.toHaveTextContent("1 held");
  await act(async()=>answer(Response.json(findings)));
  expect(await screen.findByTestId("build-finding")).toBeVisible();
  expect(trigger).toHaveAccessibleName("Processed · 1 held");
  expect(screen.getByRole("link",{name:/Review evidence/})).toBeVisible();
});

it("settles while reading history without dropping focus or repeating passage navigation",async()=>{
  const reader=document.createElement("div");
  reader.className="conversation-dock__reader";
  const root=document.createElement("p");
  root.textContent=source;
  reader.append(root);
  vi.mocked(canvas.useMarkdownCanvasSession).mockReturnValue({editor:{view:{dom:root}},
    snapshot:{committed_markdown:source,committed_content_sha256:digest}} as unknown as canvas.MarkdownCanvasSessionValue);
  const rect=Object.getOwnPropertyDescriptor(Range.prototype,"getBoundingClientRect");
  Object.defineProperty(Range.prototype,"getBoundingClientRect",{configurable:true,value:()=>({top:60})});
  try {
    let answer!:(res:Response)=>void;
    const fetch=vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(Response.json(findings))
      .mockResolvedValueOnce(Response.json(earlier))
      .mockImplementationOnce(()=>new Promise(resolve=>{answer=resolve;}));
    const app=render(view("reconciling"));
    fireEvent.click(screen.getByTestId("build-receipt-button"));
    const button=await screen.findByTestId("build-finding");
    fireEvent.click(button);
    expect(reader.scrollTop).toBe(60);
    fireEvent.click(screen.getByTestId("build-history-open"));
    const link=await screen.findByRole("link",{name:/Session 29/});
    link.focus();
    reader.scrollTop=111;
    app.rerender(view("partial"));
    expect(link).toHaveFocus();
    expect(button).toHaveAttribute("data-disposition","provisional");
    await act(async()=>answer(Response.json(findings)));
    await waitFor(()=>expect(button).toHaveAttribute("data-disposition","held"));
    expect(link).toHaveFocus();
    expect(reader.scrollTop).toBe(111);
    expect(fetch).toHaveBeenCalledTimes(3);
  } finally {
    if (rect) Object.defineProperty(Range.prototype,"getBoundingClientRect",rect);
    else Reflect.deleteProperty(Range.prototype,"getBoundingClientRect");
  }
});

it("maps a plain paragraph independently of a formatted heading and hidden destination",()=>{
  const root=document.createElement("div");
  root.innerHTML='<h1>Session 31</h1><p><a href="Bridge">map</a> and <strong>Br</strong>idge</p><p>Café Bridge</p>';
  const markdown="# Session 31\n\n[map](Bridge) and **Br**idge\n\nCafé Bridge";
  const start_byte=new TextEncoder().encode(markdown.slice(0,markdown.lastIndexOf("Bridge"))).length;
  const hidden=markdown.indexOf("Bridge");
  const ranges=passageRanges(root,markdown,[{...item,start_byte,end_byte:start_byte+6},
    {...item,key:"hidden",start_byte:hidden,end_byte:hidden+6}]);
  expect(ranges.size).toBe(1);
  expect(ranges.get(key)?.startContainer.parentElement).toBe(root.lastElementChild);
  expect(ranges.get(key)?.toString()).toBe("Bridge");
});
