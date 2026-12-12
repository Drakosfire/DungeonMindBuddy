import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement, useMemo, useRef, useState, type ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { GraphProjectionNodeView } from "../api/types";
import {
  __resetGraphNodeChipRuntimeForTests,
  GraphNodeChipRuntimeProvider,
  useGraphNodeChipRuntime,
} from "./GraphNodeChipRuntime";
import type { GraphNodeChipRuntimeValue } from "./types";

const canvasNode: GraphProjectionNodeView = {
  node_id: "creature:bubbles",
  label: "Bubbles",
  kind: "creature",
  role: "creature",
  aliases: [],
  source_domains: ["recap"],
  evidence_badges: [],
  adjacency: [],
  anchored_to_focus_session: true,
  summary: "Canvas goat",
};

const toolNode: GraphProjectionNodeView = {
  node_id: "npc:glowkindle",
  label: "Glowkindle",
  kind: "npc",
  role: "merchant",
  aliases: [],
  source_domains: ["recap"],
  evidence_badges: [],
  adjacency: [],
  anchored_to_focus_session: false,
  summary: "Tool merchant",
};

function StoreProbe() {
  const runtime = useGraphNodeChipRuntime();
  const labels = Object.values(runtime.nodeViews)
    .map((node) => node.label)
    .sort()
    .join(",");
  return createElement("div", {
    "data-testid": "store-probe",
    "data-active": runtime.activeNodeId ?? "",
    "data-labels": labels,
  });
}

function OutsideStoreProbe() {
  // TipTap NodeViews sit outside provider context and read the module store.
  const runtime = useGraphNodeChipRuntime();
  return createElement("div", {
    "data-testid": "outside-probe",
    "data-labels": Object.values(runtime.nodeViews)
      .map((node) => node.label)
      .sort()
      .join(","),
    "data-active": runtime.activeNodeId ?? "",
  });
}

function DualProviderHost({
  showTool,
}: {
  showTool: boolean;
}) {
  const canvasSelect = vi.fn();
  const toolSelect = vi.fn();
  const canvasRuntime: GraphNodeChipRuntimeValue = {
    nodeViews: { [canvasNode.node_id]: canvasNode },
    activeNodeId: canvasNode.node_id,
    onSelectNode: canvasSelect,
  };
  const toolRuntime: GraphNodeChipRuntimeValue = {
    nodeViews: { [toolNode.node_id]: toolNode },
    activeNodeId: toolNode.node_id,
    onSelectNode: toolSelect,
  };

  return createElement(
    "div",
    null,
    createElement(OutsideStoreProbe),
    createElement(
      GraphNodeChipRuntimeProvider,
      { value: canvasRuntime },
      createElement("div", { "data-testid": "canvas" }, "canvas"),
    ),
    showTool
      ? createElement(
          GraphNodeChipRuntimeProvider,
          { value: toolRuntime },
          createElement("div", { "data-testid": "tool" }, "tool"),
        )
      : null,
  );
}

describe("GraphNodeChipRuntimeProvider stack", () => {
  afterEach(() => {
    cleanup();
    __resetGraphNodeChipRuntimeForTests();
  });

  it("updates only consumers of the changed owner and restores the newest canvas", () => {
    const fromCanvas = vi.fn(), fromStore = vi.fn();
    function Probe({ observe }: { observe: (id: string | null) => void }) {
      observe(useGraphNodeChipRuntime().activeNodeId);
      return null;
    }
    const canvasProbe = <Probe observe={fromCanvas} />;
    const canvas = { nodeViews: {}, activeNodeId: "canvas", onSelectNode: vi.fn() };
    const host = render(<GraphNodeChipRuntimeProvider value={canvas}>{canvasProbe}</GraphNodeChipRuntimeProvider>);
    render(<Probe observe={fromStore} />);
    expect(fromStore).toHaveBeenLastCalledWith("canvas");
    fromCanvas.mockClear();
    const tool = render(<GraphNodeChipRuntimeProvider value={{ ...canvas, activeNodeId: "tool" }}>Tool</GraphNodeChipRuntimeProvider>);
    expect(fromStore).toHaveBeenLastCalledWith("tool");
    expect(fromCanvas).not.toHaveBeenCalled();
    fromStore.mockClear();
    host.rerender(<GraphNodeChipRuntimeProvider value={{ ...canvas, activeNodeId: "updated" }}>{canvasProbe}</GraphNodeChipRuntimeProvider>);
    expect(fromCanvas).toHaveBeenLastCalledWith("updated");
    expect(fromStore).not.toHaveBeenCalled();
    tool.unmount();
    expect(fromStore).toHaveBeenCalledExactlyOnceWith("updated");
  });

  it("restores the canvas runtime when a sibling tool provider unmounts", async () => {
    function Harness() {
      const [showTool, setShowTool] = useState(true);
      return createElement(
        "div",
        null,
        createElement(DualProviderHost, { showTool }),
        createElement(
          "button",
          { type: "button", onClick: () => setShowTool(false) },
          "Close tool",
        ),
      );
    }

    render(createElement(Harness));

    await waitFor(() => {
      expect(screen.getByTestId("outside-probe").getAttribute("data-labels")).toBe("Glowkindle");
      expect(screen.getByTestId("outside-probe").getAttribute("data-active")).toBe(
        toolNode.node_id,
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "Close tool" }));

    await waitFor(() => {
      expect(screen.queryByTestId("tool")).toBeNull();
      expect(screen.getByTestId("outside-probe").getAttribute("data-labels")).toBe("Bubbles");
      expect(screen.getByTestId("outside-probe").getAttribute("data-active")).toBe(
        canvasNode.node_id,
      );
    });
  });

  it("publishes empty defaults only when the last provider unmounts", async () => {
    function Harness() {
      const [mounted, setMounted] = useState(true);
      const runtime: GraphNodeChipRuntimeValue = {
        nodeViews: { [canvasNode.node_id]: canvasNode },
        activeNodeId: canvasNode.node_id,
        onSelectNode: () => undefined,
      };
      return createElement(
        "div",
        null,
        createElement(OutsideStoreProbe),
        mounted
          ? createElement(
              GraphNodeChipRuntimeProvider,
              { value: runtime },
              createElement(StoreProbe) as ReactNode,
            )
          : null,
        createElement(
          "button",
          { type: "button", onClick: () => setMounted(false) },
          "Unmount",
        ),
      );
    }

    render(createElement(Harness));
    await waitFor(() => {
      expect(screen.getByTestId("outside-probe").getAttribute("data-labels")).toBe("Bubbles");
    });

    fireEvent.click(screen.getByRole("button", { name: "Unmount" }));
    await waitFor(() => {
      expect(screen.getByTestId("outside-probe").getAttribute("data-labels")).toBe("");
      expect(screen.getByTestId("outside-probe").getAttribute("data-active")).toBe("");
    });
  });

  it("keeps a later sibling as store owner when an earlier provider updates", async () => {
    const updatedCanvasNode: GraphProjectionNodeView = {
      ...canvasNode,
      label: "Bubbles Updated",
      summary: "Canvas goat after edit",
    };

    function ContextProbe({ testId }: { testId: string }) {
      // Reads provider context (not the module store) so we can observe A's
      // in-place update without requiring A to own the TipTap store.
      const runtime = useGraphNodeChipRuntime();
      return createElement("div", {
        "data-testid": testId,
        "data-labels": Object.values(runtime.nodeViews)
          .map((node) => node.label)
          .sort()
          .join(","),
      });
    }

    function Harness() {
      const [showTool, setShowTool] = useState(true);
      const [canvasViews, setCanvasViews] = useState<Record<string, GraphProjectionNodeView>>({
        [canvasNode.node_id]: canvasNode,
      });
      // Stable identities: only A’s nodeViews may change. Recreating B’s runtime/callback
      // on the same render would re-push both providers and mask the leapfrog bug.
      const canvasSelect = useRef(() => undefined).current;
      const toolRuntime = useRef<GraphNodeChipRuntimeValue>({
        nodeViews: { [toolNode.node_id]: toolNode },
        activeNodeId: toolNode.node_id,
        onSelectNode: () => undefined,
      }).current;
      const canvasRuntime = useMemo(
        () => ({
          nodeViews: canvasViews,
          activeNodeId: canvasNode.node_id,
          onSelectNode: canvasSelect,
        }),
        [canvasSelect, canvasViews],
      );

      return createElement(
        "div",
        null,
        createElement(OutsideStoreProbe),
        createElement(
          GraphNodeChipRuntimeProvider,
          { value: canvasRuntime },
          createElement(ContextProbe, { testId: "canvas-context-probe" }),
        ),
        showTool
          ? createElement(
              GraphNodeChipRuntimeProvider,
              { value: toolRuntime },
              createElement("div", { "data-testid": "tool" }, "tool"),
            )
          : null,
        createElement(
          "button",
          {
            type: "button",
            onClick: () =>
              setCanvasViews({
                [updatedCanvasNode.node_id]: updatedCanvasNode,
              }),
          },
          "Update canvas",
        ),
        createElement(
          "button",
          { type: "button", onClick: () => setShowTool(false) },
          "Close tool",
        ),
      );
    }

    render(createElement(Harness));

    await waitFor(() => {
      expect(screen.getByTestId("outside-probe").getAttribute("data-labels")).toBe("Glowkindle");
      expect(screen.getByTestId("outside-probe").getAttribute("data-active")).toBe(
        toolNode.node_id,
      );
      expect(screen.getByTestId("canvas-context-probe").getAttribute("data-labels")).toBe(
        "Bubbles",
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "Update canvas" }));

    await waitFor(() => {
      // A’s context must reflect the update (proves the value landed),
      // while the module store must still be owned by stable B.
      expect(screen.getByTestId("canvas-context-probe").getAttribute("data-labels")).toBe(
        "Bubbles Updated",
      );
      expect(screen.getByTestId("outside-probe").getAttribute("data-labels")).toBe("Glowkindle");
      expect(screen.getByTestId("outside-probe").getAttribute("data-active")).toBe(
        toolNode.node_id,
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "Close tool" }));

    await waitFor(() => {
      expect(screen.queryByTestId("tool")).toBeNull();
      // Latest A value — not the pre-update Bubbles snapshot.
      expect(screen.getByTestId("outside-probe").getAttribute("data-labels")).toBe(
        "Bubbles Updated",
      );
      expect(screen.getByTestId("outside-probe").getAttribute("data-active")).toBe(
        canvasNode.node_id,
      );
    });
  });
});
