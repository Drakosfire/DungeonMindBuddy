import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AgentInteractionProvider } from "../agentInteraction/AgentInteractionProvider";
import { SurfaceContextProvider, useSurfaceContextContribution } from "../surfaceInteraction/contextHost";
import { PeekClaim, PeekRegionProvider } from "../surfaceInteraction/peekHost";
import { AppChrome } from "./AppChrome";

afterEach(() => vi.unstubAllGlobals());

function renderIngestChrome(withPeek: boolean) {
  const onDismiss = vi.fn();
  const view = render(
    <AgentInteractionProvider>
      <PeekRegionProvider>
        <AppChrome activeRoute="ingest"><main>Recap center</main></AppChrome>
        <PeekClaim kind="world-object" active={withPeek} label="World object" onDismiss={onDismiss}>
          <p>World peek</p>
          <button type="button" onClick={onDismiss}>Close peek</button>
        </PeekClaim>
      </PeekRegionProvider>
    </AgentInteractionProvider>,
  );
  return { ...view, onDismiss };
}

function ResponsiveHarness() {
  const [open, setOpen] = useState(false);
  return (
    <AgentInteractionProvider>
      <PeekRegionProvider>
        <button type="button" onClick={() => setOpen(true)}>Open secondary</button>
        <AppChrome activeRoute="ingest">
          <main data-testid="recap-sentinel">
            Recap center
            <div data-testid="recap-scroll-region" />
          </main>
        </AppChrome>
        <PeekClaim kind="world-object" active={open} label="World object" onDismiss={() => setOpen(false)}>
          <p>World peek</p>
          <button type="button" onClick={() => setOpen(false)}>Close peek</button>
        </PeekClaim>
      </PeekRegionProvider>
    </AgentInteractionProvider>
  );
}

const prepToolbar = {
  id: "prep-test",
  surfaceIdentity: { surfaceId: "plan", instanceKey: "prep-test" },
  order: 0,
  content: <button>Prep action</button>,
};

function PrepToolbarContribution() {
  useSurfaceContextContribution(prepToolbar);
  return null;
}

function AdventureChromeHarness({ route, admitted = true, peek = false }: {
  route: "plan" | "play";
  admitted?: boolean;
  peek?: boolean;
}) {
  return <AgentInteractionProvider><SurfaceContextProvider><PeekRegionProvider>
    <PrepToolbarContribution />
    <AppChrome activeRoute={route} contextScope={{ surfaceId: route, admitted }}>
      <main>Adventure</main>
      {peek && <PeekClaim kind="world-object" active label="World object"><p>Prep reference</p></PeekClaim>}
    </AppChrome>
  </PeekRegionProvider></SurfaceContextProvider></AgentInteractionProvider>;
}

describe("persistent Adventure chrome", () => {
  it("hides retained Prep controls during admission and in Run", () => {
    const view = render(<AdventureChromeHarness route="plan" />);
    expect(screen.getByRole("button", { name: "Prep action" })).toBeVisible();
    view.rerender(<AdventureChromeHarness route="plan" admitted={false} />);
    expect(screen.queryByRole("button", { name: "Prep action" })).not.toBeInTheDocument();
    view.rerender(<AdventureChromeHarness route="play" />);
    expect(screen.queryByRole("button", { name: "Prep action" })).not.toBeInTheDocument();
  });

  it("does not restore Prep's narrow scroll position in Run when the Prep Peek closes", () => {
    vi.stubGlobal("matchMedia", vi.fn(() => ({ matches: true })));
    const scrollTo = vi.fn();
    vi.stubGlobal("scrollTo", scrollTo);
    vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
      callback(0);
      return 1;
    });
    Object.defineProperty(window, "scrollY", { configurable: true, value: 432 });
    const view = render(<AdventureChromeHarness route="plan" />);
    view.rerender(<AdventureChromeHarness route="plan" peek />);
    expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: "auto" });
    scrollTo.mockClear();
    view.rerender(<AdventureChromeHarness route="play" admitted={false} />);
    view.rerender(<AdventureChromeHarness route="play" />);
    expect(scrollTo).not.toHaveBeenCalled();
  });
});

describe("AppChrome Ingest peek composition", () => {
  it("offers a first keyboard stop that moves focus past navigation to the main region", async () => {
    const user = userEvent.setup();
    render(<AgentInteractionProvider><PeekRegionProvider><AppChrome activeRoute="build"><main><button>First content action</button></main></AppChrome></PeekRegionProvider></AgentInteractionProvider>);
    await user.tab();
    const skip = screen.getByRole("link", { name: "Skip to content" });
    expect(skip).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("main")).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "First content action" })).toHaveFocus();
  });

  it("focuses the workspace when a surface has no main landmark", async () => {
    const user = userEvent.setup();
    render(<AgentInteractionProvider><PeekRegionProvider><AppChrome activeRoute="graph"><div>Graph canvas</div></AppChrome></PeekRegionProvider></AgentInteractionProvider>);
    await user.click(screen.getByRole("link", { name: "Skip to content" }));
    expect(document.querySelector(".app-wrap")).toHaveFocus();
  });

  it("opts Plan into a bounded center with an initially hidden shared peek outside navigation", () => {
    render(<AgentInteractionProvider><PeekRegionProvider><AppChrome activeRoute="plan" workspaceLayout="bounded"><main>Plan dock</main></AppChrome></PeekRegionProvider></AgentInteractionProvider>);
    const workspace = document.querySelector(".app-chrome-workspace");
    expect(document.querySelector('.app-wrap')).toHaveAttribute("data-workspace-layout", "bounded");
    expect(workspace).toContainElement(screen.getByText("Plan dock"));
    expect(workspace).not.toContainElement(screen.getByTestId("app-chrome-header"));
    expect(screen.getByTestId("app-peek-region")).toHaveAttribute("hidden");
  });
  it("keeps the Play navbar outside the reflowing chat workspace", () => {
    render(<AgentInteractionProvider><PeekRegionProvider><AppChrome activeRoute="play"><main>Play scene</main></AppChrome></PeekRegionProvider></AgentInteractionProvider>);
    const workspace = screen.getByTestId("app-chrome-play-workspace");
    expect(workspace).toContainElement(screen.getByText("Play scene"));
    expect(workspace).not.toContainElement(screen.getByTestId("app-chrome-header"));
  });
  it("keeps Build content in a stable center with a hidden shared peek", () => {
    render(<AgentInteractionProvider><PeekRegionProvider><AppChrome activeRoute="build"><main>Build source</main></AppChrome></PeekRegionProvider></AgentInteractionProvider>);
    expect(document.querySelector('.app-wrap')).toHaveAttribute("data-workspace-layout", "content");
    expect(document.querySelector('.app-chrome-workspace')).toContainElement(screen.getByText("Build source"));
    expect(screen.getByTestId("app-peek-region")).toHaveAttribute("hidden");
    expect(screen.getByText("Build source")).toBeInTheDocument();
  });
  it.each(["plan", "play", "build", "ingest"] as const)("keeps %s navigation outside its content width", (activeRoute) => {
    render(<AgentInteractionProvider><PeekRegionProvider><AppChrome activeRoute={activeRoute}><main>Surface body</main></AppChrome></PeekRegionProvider></AgentInteractionProvider>);
    const header = screen.getByTestId("app-chrome-header");
    const wrap = document.querySelector(".app-wrap");
    expect(header.parentElement).toHaveClass("app-shell-layout");
    expect(wrap?.parentElement).toBe(header.parentElement);
    expect(wrap).not.toContainElement(header);
    expect(wrap).toContainElement(screen.getByText("Surface body"));
  });
  it("keeps Nav outside the CENTER/PEEK workspace and collapses an empty Peek", () => {
    renderIngestChrome(false);
    const header = screen.getByTestId("app-chrome-header");
    const workspace = document.querySelector(".app-chrome-workspace");
    expect(header).not.toBeNull();
    expect(workspace).not.toBeNull();
    expect(workspace).not.toContainElement(header);
    expect(screen.getByText("Recap center")).toBeInTheDocument();
    expect(screen.getByTestId("app-peek-region")).toHaveAttribute("hidden");
  });

  it("measures the shared chrome edge and resets it when scrolled above the viewport", () => {
    const callbacks: ResizeObserverCallback[] = [];
    class TestResizeObserver implements ResizeObserver {
      constructor(callback: ResizeObserverCallback) {
        callbacks.push(callback);
      }
      observe(_target: Element, _options?: ResizeObserverOptions) {}
      unobserve(_target: Element) {}
      disconnect() {}
      takeRecords(): ResizeObserverEntry[] { return []; }
    }
    vi.stubGlobal("ResizeObserver", TestResizeObserver);

    const previousTop = document.documentElement.style.getPropertyValue("--app-chrome-top");
    const view = renderIngestChrome(false);
    const header = screen.getByTestId("app-chrome-header");
    let bottom = 142;
    vi.spyOn(header, "getBoundingClientRect").mockImplementation(() => ({
      x: 0,
      y: 0,
      top: 0,
      left: 0,
      right: 900,
      bottom,
      width: 900,
      height: bottom,
      toJSON: () => ({}),
    }) as DOMRect);

    const measure = callbacks[callbacks.length - 1];
    expect(measure).toBeDefined();
    measure?.([], {} as ResizeObserver);
    expect(document.documentElement.style.getPropertyValue("--app-chrome-top")).toBe("142px");

    const write = vi.spyOn(document.documentElement.style, "setProperty");
    window.dispatchEvent(new Event("scroll"));
    expect(write).not.toHaveBeenCalledWith("--app-chrome-top", "142px");
    write.mockRestore();

    bottom = -18;
    window.dispatchEvent(new Event("scroll"));
    expect(document.documentElement.style.getPropertyValue("--app-chrome-top")).toBe("0px");

    bottom = 226;
    measure?.([], {} as ResizeObserver);
    expect(document.documentElement.style.getPropertyValue("--app-chrome-top")).toBe("226px");

    view.unmount();
    expect(document.documentElement.style.getPropertyValue("--app-chrome-top")).toBe(previousTop);

    bottom = 48;
    window.dispatchEvent(new Event("scroll"));
    expect(document.documentElement.style.getPropertyValue("--app-chrome-top")).toBe(previousTop);
  });

  it("composes populated Peek beside the still-mounted CENTER", () => {
    const { onDismiss } = renderIngestChrome(true);
    expect(screen.getByText("Recap center")).toBeInTheDocument();
    expect(screen.getByTestId("app-peek-region")).not.toHaveAttribute("hidden");
    expect(screen.getByText("World peek")).toBeVisible();
    expect(screen.queryByTestId("secondary-context-dismiss")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "← Back" })).not.toBeInTheDocument();
    const workspace = document.querySelector(".app-chrome-workspace");
    expect(workspace?.querySelector(".app-chrome-center")).not.toBeNull();
    expect(workspace?.querySelector(".app-peek-region")).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Close peek" }));
    expect(onDismiss).toHaveBeenCalledOnce();
  });

  it("keeps CENTER mounted and restores narrow reading position after the final dismiss", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("matchMedia", vi.fn(() => ({ matches: true })));
    vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
      callback(0);
      return 1;
    });
    const scrollTo = vi.fn();
    vi.stubGlobal("scrollTo", scrollTo);
    Object.defineProperty(window, "scrollY", { configurable: true, value: 432 });

    render(<ResponsiveHarness />);
    const sentinel = screen.getByTestId("recap-sentinel");
    const readingRegion = screen.getByTestId("recap-scroll-region");
    readingRegion.scrollTop = 275;
    fireEvent.scroll(readingRegion);
    await user.click(screen.getByRole("button", { name: "Open secondary" }));
    expect(sentinel).toBeInTheDocument();
    expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: "auto" });
    readingRegion.scrollTop = 0;

    await user.click(screen.getByRole("button", { name: "Close peek" }));
    expect(sentinel).toBeInTheDocument();
    expect(scrollTo).toHaveBeenLastCalledWith({ top: 432, behavior: "auto" });
    expect(readingRegion.scrollTop).toBe(275);
  });
});
