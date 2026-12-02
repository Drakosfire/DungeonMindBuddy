import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { BrowserReplyTiming } from "../../agentInteraction/browserReplyTiming";
import type { WorldAgentConversationHistoryTurn } from "../../api/types";
import { BrowserReplyDiagnostics, TraceTabContext } from "./ConversationReplyDetails";

it("reads local marks only for the matching current turn with Diagnostics open", () => {
  const timing = new BrowserReplyTiming("build", "scope", "client", performance.now());
  timing.conversationId = "conversation";
  timing.idempotencyKey = "correlation";
  const finish = timing.startSendWork("recovery-envelope");
  expect(timing.startSendWork("recovery-envelope")).toBeUndefined();
  finish?.();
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
    const sendWork = screen.getByRole("table", {name:"Browser Send preparation"});
    expect(sendWork).toHaveTextContent("Save recovery request");
    expect(sendWork).not.toHaveTextContent("Unobserved");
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
