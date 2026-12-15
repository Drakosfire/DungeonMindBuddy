import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useMemo, useCallback } from "react";
import { beforeEach, describe, expect, it } from "vitest";
import { useConversationPlacement } from "../ui/conversationPlacement";
beforeEach(() => window.localStorage.setItem("buddy.conversation.placement", "side"));
function PlacementControls() { const [,set] = useConversationPlacement(); return <><button onClick={()=>set("bottom")}>Bottom</button><button onClick={()=>set("side")}>Side</button><button onClick={()=>set("float")}>Float</button></> }

import { AgentInteractionChrome } from "./AgentInteractionChrome";
import { AgentInteractionProvider } from "./AgentInteractionProvider";
import { AskPluginSlotProvider, useRegisterAskPluginPresence, useAskPluginSlot, useOwnedAskHostRef } from "./AskPluginSlot";
import { usePublishAgentSurfaceContext } from "./usePublishAgentSurfaceContext";

function PublishBuildContext() {
  const context = useMemo(
    () => ({
      surfaceId: "build",
      label: "Build lore",
      campaignId: "longmont-c2",
      documentId: "doc-1",
      sessionNumber: 22,
      ambientSummary: "Build worldbuilding document",
      sourceEnvelope: null,
    }),
    [],
  );
  usePublishAgentSurfaceContext(context);
  return null;
}

function PublishIngestContext() {
  const context = useMemo(
    () => ({
      surfaceId: "ingest",
      label: "Memory Ingest",
      campaignId: "longmont-c2",
      documentId: null,
      sessionNumber: 22,
      ambientSummary: "Graph Review · longmont-c2 · session 22",
      sourceEnvelope: null,
    }),
    [],
  );
  usePublishAgentSurfaceContext(context);
  return null;
}

function PublishPlanContext() {
  const context = useMemo(
    () => ({
      surfaceId: "plan",
      label: "World Plan",
      campaignId: "world-plan:world-1",
      documentId: "plan-1",
      sessionNumber: null,
      ambientSummary: "Saved World Plan",
      sourceEnvelope: null,
    }),
    [],
  );
  usePublishAgentSurfaceContext(context);
  return null;
}

function PublishPlayContext() {
  const context = useMemo(
    () => ({
      surfaceId: "play",
      label: "World Play",
      campaignId: "world-plan:world-1",
      documentId: "run-1",
      sessionNumber: null,
      ambientSummary: "Admitted World Run",
      sourceEnvelope: null,
    }),
    [],
  );
  usePublishAgentSurfaceContext(context);
  return null;
}

describe("AgentInteractionChrome", () => {
  afterEach(() => vi.unstubAllGlobals());
  function RegisterAsk({ present = true }: { present?: boolean }) {
    useRegisterAskPluginPresence(present);
    const {setMenuHost}=useAskPluginSlot();
    return present ? <div ref={setMenuHost} data-testid="conversation-menu-host"/> : null;
  }

  it("opens Play in its companion shell with one conversation close path", async () => {
    const user = userEvent.setup();
    render(
      <AgentInteractionProvider>
        <AskPluginSlotProvider>
          <PublishPlayContext />
          <PlacementControls />
          <RegisterAsk />
          <AgentInteractionChrome />
        </AskPluginSlotProvider>
      </AgentInteractionProvider>,
    );

    await user.click(screen.getByRole("button", { name: "Open" }));
    expect(screen.getByTestId("agent-interaction-chrome")).toHaveClass("agent-interaction-shell--play", "open");
    const host = screen.getByTestId("agent-interaction-ask-host");
    expect(host).toBeInTheDocument();
    expect(screen.getByTestId("agent-interaction-chrome")).toHaveAttribute("data-play-layout", "side");

    await user.click(screen.getByRole("button", { name: "Bottom", exact: true }));
    expect(screen.getByTestId("agent-interaction-chrome")).toHaveAttribute("data-play-layout", "bottom");
    expect(screen.getByTestId("agent-interaction-ask-host")).toBe(host);
    await user.click(screen.getByRole("button", { name: "Side", exact: true }));
    expect(screen.getByTestId("agent-interaction-chrome")).toHaveAttribute("data-play-layout", "side");
    expect(screen.getByTestId("agent-interaction-ask-host")).toBe(host);
    await user.click(screen.getByRole("button", {name:"Float",exact:true}));
    expect(screen.getByTestId("agent-interaction-chrome")).toHaveAttribute("data-play-layout","float");
    expect(screen.queryByRole("button", { name: "Close chat" })).not.toBeInTheDocument();
  });

  it("uses bottom chat on narrow Play without changing the host", async () => {
    vi.stubGlobal("matchMedia", vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })));
    render(<AgentInteractionProvider><AskPluginSlotProvider><PublishPlayContext /><RegisterAsk /><AgentInteractionChrome /></AskPluginSlotProvider></AgentInteractionProvider>);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));

    expect(screen.getByTestId("agent-interaction-chrome")).toHaveAttribute("data-play-layout", "bottom");
  });

  it("renders no Agent chrome or Open action without a registered Ask plugin", () => {
    render(
      <AgentInteractionProvider>
        <AskPluginSlotProvider>
          <PublishBuildContext />
          <AgentInteractionChrome />
        </AskPluginSlotProvider>
      </AgentInteractionProvider>,
    );

    expect(screen.queryByTestId("agent-interaction-chrome")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Open" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Plan" })).not.toBeInTheDocument();
  });

  it("derives presence from plugin registration rather than the published surface", () => {
    render(
      <AgentInteractionProvider>
        <AskPluginSlotProvider>
          <PublishIngestContext />
          <RegisterAsk />
          <AgentInteractionChrome />
        </AskPluginSlotProvider>
      </AgentInteractionProvider>,
    );

    expect(screen.getByTestId("agent-interaction-chrome")).toHaveAttribute(
      "data-surface-id",
      "ingest",
    );
    const open = screen.getByRole("button", { name: "Open" });
    expect(open).toHaveAttribute("title");
    expect(open.getAttribute("title")).toMatch(/Ask DungeonBuddy · Ingest · New thread/i);
    expect(open.getAttribute("title")).toMatch(/Graph Review · longmont-c2/i);
    expect(open.querySelector("img")).toHaveAttribute("src", expect.stringContaining("dungeonbuddy-agent-launcher.webp"));
    expect(screen.getByTestId("agent-interaction-bar")).toHaveTextContent("");
  });

  it("preserves pane state while plugin presence temporarily disappears", async () => {
    const user = userEvent.setup();
    const view = render(
      <AgentInteractionProvider>
        <AskPluginSlotProvider>
          <RegisterAsk />
          <AgentInteractionChrome />
        </AskPluginSlotProvider>
      </AgentInteractionProvider>,
    );

    await user.click(screen.getByRole("button", { name: "Open" }));
    expect(screen.getByTestId("agent-interaction-chrome")).toHaveClass("open");
    expect(screen.getByRole("button", { name: "Close chat" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Close chat" }));
    expect(screen.getByTestId("agent-interaction-chrome")).not.toHaveClass("open");
    await user.click(screen.getByRole("button", { name: "Open" }));

    view.rerender(
      <AgentInteractionProvider>
        <AskPluginSlotProvider>
          <RegisterAsk present={false} />
          <AgentInteractionChrome />
        </AskPluginSlotProvider>
      </AgentInteractionProvider>,
    );
    expect(screen.queryByTestId("agent-interaction-chrome")).not.toBeInTheDocument();

    view.rerender(
      <AgentInteractionProvider>
        <AskPluginSlotProvider>
          <RegisterAsk />
          <AgentInteractionChrome />
        </AskPluginSlotProvider>
      </AgentInteractionProvider>,
    );
    expect(screen.getByTestId("agent-interaction-chrome")).toHaveClass("open");
  });

  it("never creates a second Plan panel when Prep is between workspace hosts", () => {
    render(<AgentInteractionProvider><AskPluginSlotProvider>
      <PublishPlanContext /><RegisterAsk /><AgentInteractionChrome />
    </AskPluginSlotProvider></AgentInteractionProvider>);
    expect(screen.queryByTestId("agent-interaction-chrome")).not.toBeInTheDocument();
    expect(screen.queryByTestId("agent-interaction-ask-host")).not.toBeInTheDocument();
  });
});

function DocumentWorkspace({ready, surface = "plan"}:{ready:boolean; surface?: "plan" | "build"}) {
  const {registerLauncher}=useAskPluginSlot();
  useRegisterAskPluginPresence(ready);
  const ref = useCallback((element: HTMLDivElement | null) => {
    if (element) return registerLauncher({element, surface});
  }, [registerLauncher, surface]);
  return <div data-testid="document-launcher-host" ref={ref}/>;
}

it("uses the mounted dock when Build context outlives navigation to an empty Adventure", () => {
  const workspace = (build: boolean, adventure: boolean) => <AgentInteractionProvider><AskPluginSlotProvider>
    <PublishBuildContext />
    {build && <DocumentWorkspace ready={false} surface="build"/>}
    {adventure && <DocumentWorkspace ready={false} surface="plan"/>}
    <AgentInteractionChrome/>
  </AskPluginSlotProvider></AgentInteractionProvider>;
  const view = render(workspace(true, false));
  expect(screen.getByTestId("agent-interaction-open")).toHaveAttribute("title", "Ask DungeonBuddy · Build");
  view.rerender(workspace(true, true));
  const launcher = screen.getByTestId("agent-interaction-open");
  view.rerender(workspace(false, true));
  expect(screen.getByTestId("agent-interaction-open")).toBe(launcher);
  expect(screen.getByTestId("agent-interaction-open")).toHaveAttribute("title", "Ask DungeonBuddy · Adventure");
});

it('keeps the document-owned launcher usable before saved-object readiness and through readiness changes',async()=>{
  const user=userEvent.setup();
  function Workspace({ready}:{ready:boolean}) {return <AgentInteractionProvider><AskPluginSlotProvider><PublishPlanContext /><DocumentWorkspace ready={ready}/><AgentInteractionChrome/></AskPluginSlotProvider></AgentInteractionProvider>;}
  const view=render(<Workspace ready={false}/>);
  const button=await screen.findByTestId('agent-interaction-open');expect(screen.getByTestId('document-launcher-host')).toContainElement(button);
  expect(button).toHaveAttribute('aria-expanded','false');await user.click(button);expect(button).toHaveAttribute('aria-expanded','true');
  view.rerender(<Workspace ready/>);expect(screen.getByTestId('agent-interaction-open')).toBe(button);
  view.rerender(<Workspace ready={false}/>);expect(screen.getByTestId('agent-interaction-open')).toBe(button);expect(button).toHaveAttribute('aria-expanded','true');
});

it.each(['chrome', 'workspace'] as const)('keeps the successor host when the previous %s host releases late', previous => {
  const callbacks: Record<string, (node: HTMLElement | null) => void> = {};
  function Owner({name}: {name: string}) {
    callbacks[name] = useOwnedAskHostRef();
    return <div data-testid={name} />;
  }
  function CurrentHost() {
    const slot = useAskPluginSlot();
    return <output data-testid="current">{slot.hostElement?.dataset.testid ?? 'none'}</output>;
  }
  render(<AskPluginSlotProvider><Owner name="chrome" /><Owner name="workspace" /><CurrentHost /></AskPluginSlotProvider>);
  const next = previous === 'chrome' ? 'workspace' : 'chrome';
  act(() => callbacks[previous]!(screen.getByTestId(previous)));
  act(() => callbacks[next]!(screen.getByTestId(next)));
  act(() => callbacks[previous]!(null));
  expect(screen.getByTestId('current')).toHaveTextContent(next);
  act(() => callbacks[next]!(null));
  expect(screen.getByTestId('current')).toHaveTextContent('none');
});
