import { render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { BrowserReplyTiming } from "../../agentInteraction/browserReplyTiming";
import type { WorldAgentConversationHistoryTurn } from "../../api/types";
import { BrowserReplyDiagnostics, TraceTabContext } from "./ConversationReplyDetails";

it.each([true, false])("freezes recovery startup at the first Active messages request (pane open: %s)", paneOpen => {
  vi.stubGlobal("navigation", {activation:{entry:{key:"entry"}}});
  const navigation = {type:"reload", startTime:0, requestStart:10, responseStart:20, responseEnd:30,
    domInteractive:40, domContentLoadedEventEnd:80, loadEventEnd:100} as PerformanceNavigationTiming;
  vi.spyOn(performance, "getEntriesByType").mockReturnValue([navigation]);
  const now = vi.spyOn(performance, "now").mockReturnValue(50);
  const origin = performance.timeOrigin;
  try {
    const timing = BrowserReplyTiming.resume("plan", "scope", [{turnId:"client", conversationId:"conversation",
      checkpoint:["entry", origin - 400, 200]}], 45)!;
    expect(timing.recoveryStartup()).toBeNull();
    if (paneOpen) { now.mockReturnValue(55); timing.observeRecoveryPaneOpen(); }
    const refresh = timing.startHistoryRefresh()!;
    now.mockReturnValue(60);
    refresh.start("active-message-request");
    expect(timing.recoveryStartup()).toEqual(expect.arrayContaining([
      ["Reload navigation started", 200], ["Navigation request started", 210],
      ["Document response started", 220], ["Document response ended", 230],
      ["Document interactive", 240], ["Pending Send storage read started", 245],
      ["Pending Send qualified for recovery", 250], ["First active-message request observed", 260],
    ]));
    const frozen = timing.recoveryStartup();
    now.mockReturnValue(120);
    timing.observeRecoveryPaneOpen();
    refresh.start("active-message-request");
    expect(timing.recoveryStartup()).toEqual(frozen);
    timing.idempotencyKey = "correlation";
    timing.mark("saved-reply-render", 125, "saved");
    const turn = {turn_id:"saved", idempotency_key:"correlation", provenance:{surface_id:"plan"}} as WorldAgentConversationHistoryTurn;
    render(<TraceTabContext.Provider value="diagnostics"><BrowserReplyDiagnostics open timing={timing} turn={turn} conversationId="conversation" /></TraceTabContext.Provider>);
    const table = screen.getByRole("table", {name:"Browser recovery startup"});
    expect(within(table).getByRole("row", {name:/First active-message request observed/})).toHaveTextContent("260.0 ms");
    expect(Boolean(within(table).queryByRole("row", {name:/Buddy pane observed open/}))).toBe(paneOpen);
    expect(table).not.toHaveTextContent("DOMContentLoaded handlers finished");
    expect(table).not.toHaveTextContent("Window load handlers finished");
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
});

it("reads local marks only for the matching current turn with Diagnostics open", () => {
  const timing = new BrowserReplyTiming("build", "scope", "client", performance.now());
  timing.conversationId = "conversation";
  timing.idempotencyKey = "correlation";
  const finish = timing.startSendWork("recovery-envelope");
  expect(timing.startSendWork("recovery-envelope")).toBeUndefined();
  finish?.();
  const refresh = timing.startHistoryRefresh()!;
  const requestId = "2".repeat(32);
  refresh.start("active-message-request")?.(requestId);
  refresh.start("active-message-json")?.("3".repeat(32));
  refresh.start("active-message-request")?.("not-an-id");
  const publication = refresh.publication("active-messages");
  refresh.finish("completed");
  timing.recordSavedPublication(publication, performance.now());
  timing.mark("preparation-shown");
  timing.mark("preparation-ended");
  timing.mark("saved-reply-render", undefined, "saved");
  const turn = {
    turn_id: "saved", idempotency_key: "correlation",
    provenance: { surface_id: "build" },
  } as WorldAgentConversationHistoryTurn;
  const read = vi.spyOn(performance, "getEntriesByName");
  try {
    const panel = (open: boolean, savedTurn = turn, conversationId = "conversation") =>
      <TraceTabContext.Provider value="diagnostics">
        <BrowserReplyDiagnostics open={open} timing={timing} turn={savedTurn} conversationId={conversationId} />
      </TraceTabContext.Provider>;
    const { rerender } = render(panel(false));
    rerender(panel(true, {...turn, idempotency_key:"unrelated"}));
    rerender(panel(true, turn, "other-conversation"));
    expect(read).not.toHaveBeenCalled();
    expect(screen.queryByRole("region", {name:"Browser reply timing"})).not.toBeInTheDocument();
    rerender(panel(true));
    expect(screen.getByRole("region", {name:"Browser reply timing"})).toHaveTextContent("Saved reply rendered");
    for (const label of ["Getting things ready first shown", "Getting things ready first cleared"]) {
      expect(screen.getByText(label).nextElementSibling).toHaveTextContent(/ms$/);
    }
    const sendWork = screen.getByRole("table", {name:"Browser Send preparation"});
    expect(sendWork).toHaveTextContent("Save recovery request");
    expect(sendWork).not.toHaveTextContent("Unobserved");
    expect(sendWork).not.toHaveTextContent("Server receipt");
    expect(screen.getByRole("region", {name:"Browser saved reply delivery"})).toHaveTextContent("Active message page from refresh 1");
    const history = screen.getByRole("table", {name:"Browser history refreshes"});
    expect(history).toHaveTextContent("Active messages request");
    expect(history).toHaveTextContent(requestId);
    expect(history).not.toHaveTextContent("3".repeat(32));
    expect(history).not.toHaveTextContent("not-an-id");
    expect(timing.startHistoryRefresh()).toBeUndefined();
    expect(read).toHaveBeenCalled();

    new BrowserReplyTiming("build", "scope", "new-client", performance.now());
    expect(timing.sendIntervals()).toEqual([]);
    read.mockClear();
    rerender(panel(true));
    expect(read).not.toHaveBeenCalled();
    expect(screen.queryByRole("region", {name:"Browser reply timing"})).not.toBeInTheDocument();
  } finally {
    read.mockRestore();
  }
});

it("shows the committed Plan receipt on the request row only", () => {
  const timing = new BrowserReplyTiming("plan", "scope", "client-plan", performance.now());
  timing.conversationId = "plan-conversation";
  timing.idempotencyKey = "plan-correlation";
  const receipt = "b".repeat(32);
  timing.startSendWork("committed-revision-request")?.(receipt);
  timing.startSendWork("committed-revision-json")?.("c".repeat(32));
  timing.startSendWork("committed-revision-verification")?.();
  timing.mark("saved-reply-render", undefined, "saved-plan");
  const turn = {turn_id:"saved-plan", idempotency_key:"plan-correlation",
    provenance:{surface_id:"plan"}} as WorldAgentConversationHistoryTurn;
  render(<TraceTabContext.Provider value="diagnostics">
    <BrowserReplyDiagnostics open timing={timing} turn={turn} conversationId="plan-conversation" />
  </TraceTabContext.Provider>);
  expect(screen.getByRole("row", {name:/Committed Plan revision request/})).toHaveTextContent(receipt);
  expect(screen.getByRole("table", {name:"Browser Send preparation"})).not.toHaveTextContent("c".repeat(32));
});

it("bounds repeated refresh observations and does not complete an aborted read", () => {
  const timing = new BrowserReplyTiming("plan", "scope", "client", performance.now());
  for (let i = 0; i < 10; i++) {
    const refresh = timing.startHistoryRefresh()!;
    const returned = refresh.start("active-message-request");
    if (i === 9) {
      refresh.finish("aborted");
      returned?.();
      refresh.finish("completed");
    } else {
      returned?.();
      refresh.finish("completed");
    }
  }
  const delivery = timing.historyDelivery()!;
  expect(delivery.omittedRefreshes).toBe(2);
  expect(delivery.refreshes[0].number).toBe(3);
  expect(delivery.activeMessageRequests).toBe(10);
  expect(delivery.refreshes.at(-1)).toMatchObject({outcome:"aborted", work:[{endMs:null}]});
  const next = new BrowserReplyTiming("plan", "scope", "next", performance.now());
  const old = timing.historyDelivery();
  expect(old).toBeNull();
  expect(next.historyDelivery()?.activeMessageRequests).toBe(0);
});

it.each(["build", "plan", "play"] as const)("joins %s recovery to the original Send only on the exact saved reply", surface => {
  vi.stubGlobal("navigation", {currentEntry:{key:"later-entry"}, activation:{entry:{key:"same-entry"}}});
  const navigation = vi.spyOn(performance, "getEntriesByType").mockReturnValue([
    { type: "reload" } as PerformanceNavigationTiming,
  ]);
  try {
    const timeOrigin = performance.timeOrigin;
    const candidate = (checkpoint: unknown, turnId = "client") => ({checkpoint, turnId, conversationId:"conversation"});
    const resume = (...candidates: ReturnType<typeof candidate>[]) => BrowserReplyTiming.resume(surface, "scope", candidates);
    expect(resume(candidate(["same-entry", timeOrigin, 0]))).toBeNull();
    expect(resume(candidate(["same-entry", timeOrigin - 400, Number.NaN]))).toBeNull();
    expect(resume(candidate(["other-entry", timeOrigin - 400, 200]))).toBeNull();
    const valid = candidate(["same-entry", timeOrigin - 400, 200]);
    expect(resume(valid, {...valid,turnId:"another-client"})).toBeNull();
    const timing = resume(valid, candidate(["other-entry", timeOrigin - 800, 100], "cross-tab"))!;
    timing.idempotencyKey = "accepted-correlation";
    const refresh = timing.startHistoryRefresh()!;
    const receipt = "f".repeat(32);
    refresh.start("active-message-request")?.(receipt);
    timing.recordSavedPublication(refresh.publication("active-messages"), performance.now());
    refresh.finish("completed");
    timing.mark("saved-reply-render", 50, "saved");
    const savedTurn = {
      turn_id: "saved", idempotency_key: "accepted-correlation", provenance: {surface_id:surface},
    } as WorldAgentConversationHistoryTurn;
    const diagnostics = (turn: WorldAgentConversationHistoryTurn, conversationId = "conversation") =>
      <TraceTabContext.Provider value="diagnostics">
        <BrowserReplyDiagnostics open timing={timing} turn={turn} conversationId={conversationId} />
      </TraceTabContext.Provider>;
    const {rerender} = render(diagnostics({...savedTurn, idempotency_key:"other"}));
    expect(screen.queryByRole("region", {name:"Browser reply timing"})).not.toBeInTheDocument();
    rerender(diagnostics(savedTurn, "other-conversation"));
    expect(screen.queryByRole("region", {name:"Browser reply timing"})).not.toBeInTheDocument();
    rerender(diagnostics(savedTurn));
    expect(screen.getByRole("region", {name:"Browser reply timing"})).toHaveTextContent("Elapsed from the original Send across this reload.");
    expect(timing.elapsedFromSend()?.find(row => row.phase === "saved-reply-render")?.elapsedMs).toBe(250);
    expect(timing.elapsedFromSend()?.find(row => row.phase === "request-dispatch")?.elapsedMs).toBeNull();
    expect(screen.getByRole("table", {name:"Browser history refreshes"})).toHaveTextContent(receipt);
  } finally {
    navigation.mockRestore();
    vi.unstubAllGlobals();
  }
});

it.each(["build", "plan", "play"] as const)("restores %s Send diagnostics retained at page exit", surface => {
  sessionStorage.clear();
  vi.stubGlobal("navigation", {currentEntry:{key:"entry"}, activation:{entry:{key:"entry"}}});
  vi.spyOn(performance, "getEntriesByType").mockReturnValue([{type:"reload"} as PerformanceNavigationTiming]);
  const origin = performance.timeOrigin;
  const now = vi.spyOn(performance, "now").mockReturnValue(100);
  try {
    const original = new BrowserReplyTiming(surface, "scope", "client", 100);
    const checkpoint = original.sendCheckpoint()!;
    original.startSendWork("committed-revision-request")?.("a".repeat(32));
    original.mark("request-dispatch", 120);
    original.mark("first-reply-render", 140);
    original.startSendWork("recovery-envelope");
    now.mockReturnValue(150);
    original.retainBeforePageHide();
    const key = `dmb:reply-timing:v1:${surface}`;
    const snapshot = sessionStorage.getItem(key);
    expect(snapshot).not.toBeNull();
    const documentOrigin = vi.spyOn(performance, "timeOrigin", "get").mockReturnValue(origin + 200);
    now.mockReturnValue(50);
    const resume = (scope = "scope", turnId = "client") => BrowserReplyTiming.resume(surface, scope,
      [{checkpoint, turnId, conversationId:"conversation"}]);
    const restored = resume()!;
    expect(restored.priorPageExitMs).toBe(50);
    expect(restored.elapsedFromSend()?.find(row => row.phase === "request-dispatch")?.elapsedMs).toBe(20);
    expect(restored.sendIntervals()).toMatchObject([
      {step:"committed-revision-request", serverRequestId:"a".repeat(32)},
      {step:"recovery-envelope", endMs:null},
    ]);
    restored.mark("context-ready", 40);
    restored.retainBeforePageHide();
    documentOrigin.mockReturnValue(origin + 400);
    const reloadedAgain = resume()!;
    expect(reloadedAgain.priorPageExitMs).toBe(150);
    expect(reloadedAgain.elapsedFromSend()?.find(row => row.phase === "request-dispatch")?.elapsedMs).toBe(20);
    expect(reloadedAgain.elapsedFromSend()?.find(row => row.phase === "context-ready")?.elapsedMs).toBe(140);
    reloadedAgain.idempotencyKey = "correlation";
    reloadedAgain.mark("first-reply-render", 45, "saved");
    reloadedAgain.mark("saved-reply-render", 50, "saved");
    expect(reloadedAgain.elapsedFromSend()?.find(row => row.phase === "first-reply-render")?.elapsedMs).toBe(40);
    expect(reloadedAgain.elapsedFromSend()?.find(row => row.phase === "saved-reply-render")?.elapsedMs).toBe(350);
    const turn = {turn_id:"saved", idempotency_key:"correlation", provenance:{surface_id:surface}} as WorldAgentConversationHistoryTurn;
    render(<TraceTabContext.Provider value="diagnostics"><BrowserReplyDiagnostics open timing={reloadedAgain} turn={turn} conversationId="conversation" /></TraceTabContext.Provider>);
    expect(screen.getByRole("region", {name:"Browser reply timing"})).toHaveTextContent("Saved reply rendered");
    expect(screen.getByRole("table", {name:"Browser Send preparation"})).toHaveTextContent("a".repeat(32));
    expect(resume("other")?.priorPageExitMs).toBeNull();
    expect(resume("scope", "other")?.priorPageExitMs).toBeNull();
    sessionStorage.setItem(key, "{bad json");
    expect(resume()?.priorPageExitMs).toBeNull();
    const changed = JSON.parse(snapshot!);
    changed.checkpoint[0] = "other-entry";
    sessionStorage.setItem(key, JSON.stringify(changed));
    expect(resume()?.priorPageExitMs).toBeNull();
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("unavailable"); });
    expect(resume()).not.toBeNull();
    expect(resume()?.priorPageExitMs).toBeNull();
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    sessionStorage.clear();
  }
});
