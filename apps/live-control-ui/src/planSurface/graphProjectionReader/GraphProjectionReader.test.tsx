import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { GraphProjectionNodeView } from "../../api/types";
import { session23UnionSupergraphFixture } from "../../test/unionSupergraphFixture";
import { GraphProjectionReader } from "./GraphProjectionReader";

const aldenNode: GraphProjectionNodeView = {
  node_id: "alden",
  label: "Alden",
  kind: "npc",
  role: "gate warden",
  summary: "Alden guards the western gate.",
  aliases: [],
  source_domains: [],
  evidence_badges: [],
  adjacency: [],
};

describe("GraphProjectionReader", () => {
  it("renders admitted tables without blanking the surrounding document", async () => {
    render(<GraphProjectionReader markdown={"# Supplies\n\n| Item | Count |\n| --- | --- |\n| Bandages | 16 |\n\nKeep these dry."} nodeViews={{}} sourceSpans={[]} />);
    await waitFor(() => expect(screen.getByRole("table")).toBeInTheDocument());
    expect(screen.getByRole("heading", { name: "Supplies" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Bandages" })).toBeInTheDocument();
    expect(screen.getByText("Keep these dry.")).toBeInTheDocument();
  });

  it("renders admitted read-aloud callouts and surrounding prose", async () => {
    render(<GraphProjectionReader markdown={"Before the gate.\n\n> [!READ-ALOUD]\n> Wet timber creaks underfoot.\n\nAfter the gate."} nodeViews={{}} sourceSpans={[]} />);
    await waitFor(() => expect(screen.getByText("Wet timber creaks underfoot.")).toBeInTheDocument());
    expect(screen.getByText("Wet timber creaks underfoot.").closest("details[data-md-callout=read-aloud]")).not.toBeNull();
    expect(screen.getByText("Before the gate.")).toBeInTheDocument();
    expect(screen.getByText("After the gate.")).toBeInTheDocument();
  });

  it("keeps graph pills operable inside a formatted table", async () => {
    const onInspectNode = vi.fn();
    render(<GraphProjectionReader markdown={"| Person | Duty |\n| --- | --- |\n| [Alden](dmb-node:alden) | **Gate watch** |"} nodeViews={{ alden: aldenNode }} sourceSpans={[]} onInspectNode={onInspectNode} />);
    const pill = await screen.findByRole("button", { name: "Alden" });
    fireEvent.click(pill);
    expect(onInspectNode).toHaveBeenCalledWith("alden");
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByText("Gate watch").tagName).toBe("STRONG");
    expect(screen.queryByLabelText("Graph node explorer")).not.toBeInTheDocument();
  });

  it("retains nested lists and emphasis in the shared admitted structure", async () => {
    render(<GraphProjectionReader markdown={"- **Watch the gate**\n  - Keep the *sleepers* safe.\n- Count survivors."} nodeViews={{}} sourceSpans={[]} />);
    await screen.findByText("Watch the gate");
    expect(screen.getByText("Watch the gate").tagName).toBe("STRONG");
    expect(screen.getByText("sleepers").tagName).toBe("EM");
    expect(screen.getAllByRole("list")).toHaveLength(2);
  });

  it("retains source-span identity in rich content at the mounted reader boundary", async () => {
    render(<GraphProjectionReader markdown={"> [!READ-ALOUD]\n> Wet timber creaks underfoot."} nodeViews={{}}
      sourceSpans={[{ span_id: "callout-source", kind: "paragraph", text_excerpt: "Wet timber creaks underfoot." }]} />);
    await waitFor(() => expect(screen.getByText("Wet timber creaks underfoot.")).toHaveAttribute("data-source-span-id", "callout-source"));
  });

  it("does not make rich recap content editable through keyboard input", async () => {
    render(<GraphProjectionReader markdown={"> [!READ-ALOUD]\n> Keep the gate closed."} nodeViews={{}} sourceSpans={[]} />);
    await screen.findByText("Keep the gate closed.");
    const reader = screen.getByRole("textbox");
    expect(reader).toHaveAttribute("contenteditable", "false");
    const before = reader.innerHTML;
    fireEvent.keyDown(reader, { key: "Enter", code: "Enter", keyCode: 13 });
    fireEvent.keyDown(reader, { key: "Backspace", code: "Backspace", keyCode: 8 });
    expect(reader.innerHTML).toBe(before);
  });

  it("keeps unsupported links and media as source text instead of activating them", async () => {
    const { container } = render(<GraphProjectionReader markdown={"[Unsafe](javascript:alert(1))\n\n![Map](https://example.test/map.png)"} nodeViews={{}} sourceSpans={[]} />);
    await waitFor(() => expect(container.textContent).toContain("![Map]"));
    expect(container.querySelector("img, iframe, a[href]")).toBeNull();
    const details = screen.getByLabelText("Source formatting details");
    expect(details).not.toHaveAttribute("open");
    fireEvent.click(screen.getByText("Source formatting", { exact: true }));
    expect(screen.getByText("Only saved Buddy image references are supported.")).toBeVisible();
    expect(screen.getByText("Ordinary Markdown links require an admitted URL, text label, and a plain-text optional title.")).toBeVisible();
  });

  it("does not render graph authoring UI when authoring is disabled", async () => {
    render(
      <GraphProjectionReader
        markdown="The gang arrived at the gate."
        nodeViews={{}}
        sourceSpans={[]}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText(/The gang arrived/)).toBeInTheDocument();
    });
    expect(screen.queryByTestId("graph-authoring-action")).not.toBeInTheDocument();
  });

  it("delegates graph chip inspection to an external handler when provided", async () => {
    const onInspectNode = vi.fn();

    render(
      <GraphProjectionReader
        markdown="The party met [Alden](dmb-node:alden) at the gate."
        nodeViews={{ alden: aldenNode }}
        sourceSpans={[]}
        onInspectNode={onInspectNode}
      />,
    );

    const aldenPill = await waitFor(() => {
      const pill = screen
        .getAllByRole("button", { name: "Alden" })
        .find((button) => button.classList.contains("recap-node-token"));
      expect(pill).toBeTruthy();
      return pill as HTMLButtonElement;
    });

    fireEvent.click(aldenPill);
    expect(onInspectNode).toHaveBeenCalledWith("alden");
    expect(screen.queryByLabelText("Graph node explorer")).not.toBeInTheDocument();
  });

  it("opens the internal explorer when no external inspection handler is provided", async () => {
    const edge = session23UnionSupergraphFixture.node_views.pc_caelynn.adjacency[0];
    const adjacency = Array.from({ length: 6 }, (_, index) => ({
      ...edge,
      edge_id: String(index),
      label: `Neighbor ${index + 1}`,
    }));
    render(
      <GraphProjectionReader
        markdown="The party met [Alden](dmb-node:alden) at the gate."
        nodeViews={{ alden: { ...aldenNode, adjacency } }}
        sourceSpans={[]}
      />,
    );

    const aldenPill = await waitFor(() => {
      const pill = screen
        .getAllByRole("button", { name: "Alden" })
        .find((button) => button.classList.contains("recap-node-token"));
      expect(pill).toBeTruthy();
      return pill as HTMLButtonElement;
    });

    fireEvent.click(aldenPill);
    expect(screen.getByLabelText("Graph node explorer")).toBeInTheDocument();
    expect(screen.getByText("Neighbor 5")).toBeInTheDocument();
    expect(screen.queryByText("Neighbor 6")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show all 6 connections" }));
    expect(screen.getByText("Neighbor 6")).toBeInTheDocument();
  });

  it("shows the authoring action and forwards the callback when a valid selection exists", async () => {
    const onGraphAuthoringSelection = vi.fn();
    const onGraphAuthoringAction = vi.fn();

    render(
      <GraphProjectionReader
        markdown="The gang arrived at the gate."
        nodeViews={{}}
        sourceSpans={[]}
        authoringEnabled
        authoringContext={{
          campaignId: "longmont-c1",
          sessionId: "session-2",
          graphId: "graph-c1s2",
          laneRole: "live",
        }}
        onGraphAuthoringSelection={onGraphAuthoringSelection}
        onGraphAuthoringAction={onGraphAuthoringAction}
      />,
    );

    await waitFor(() => {
      expect(document.querySelector(".ProseMirror")).toBeTruthy();
    });

    const proseMirror = document.querySelector(".ProseMirror") as HTMLElement;
    const paragraph = proseMirror.querySelector("p");
    expect(paragraph).toBeTruthy();

    const range = document.createRange();
    const textNode = paragraph!.firstChild as Text;
    const startIndex = textNode.textContent!.indexOf("gang");
    range.setStart(textNode, startIndex);
    range.setEnd(textNode, startIndex + 4);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
    fireEvent.mouseUp(proseMirror);

    await waitFor(() => {
      expect(onGraphAuthoringSelection).toHaveBeenCalledWith(
        expect.objectContaining({
          selectionKind: "text_span",
          selectedText: "gang",
          campaignId: "longmont-c1",
          sessionId: "session-2",
        }),
      );
    });

    fireEvent.click(screen.getByTestId("graph-authoring-action"));
    expect(onGraphAuthoringAction).toHaveBeenCalledWith(
      expect.objectContaining({
        selectionKind: "text_span",
        selectedText: "gang",
      }),
      "author_object",
    );
  });

  it("preserves optional source artifact identity from the authoring context", async () => {
    const onGraphAuthoringSelection = vi.fn();

    render(
      <GraphProjectionReader
        markdown="The gang arrived at the gate."
        nodeViews={{}}
        sourceSpans={[]}
        authoringEnabled
        authoringContext={{
          campaignId: "longmont-c2",
          sessionId: "session-27",
          graphId: "graph-c2s27",
          laneRole: "live",
          sourceArtifactPath: "corpus/recaps/Session 27.md",
          sourceArtifactSha256: "sha256:session-27",
          sourceArtifactId: null,
        }}
        onGraphAuthoringSelection={onGraphAuthoringSelection}
        onGraphAuthoringAction={vi.fn()}
      />,
    );

    await waitFor(() => {
      expect(document.querySelector(".ProseMirror")).toBeTruthy();
    });

    const proseMirror = document.querySelector(".ProseMirror") as HTMLElement;
    const paragraph = proseMirror.querySelector("p");
    const range = document.createRange();
    const textNode = paragraph!.firstChild as Text;
    const startIndex = textNode.textContent!.indexOf("gang");
    range.setStart(textNode, startIndex);
    range.setEnd(textNode, startIndex + 4);
    window.getSelection()?.removeAllRanges();
    window.getSelection()?.addRange(range);
    fireEvent.mouseUp(proseMirror);

    await waitFor(() => {
      expect(onGraphAuthoringSelection).toHaveBeenCalledWith(
        expect.objectContaining({
          selectedText: "gang",
          sourceArtifactPath: "corpus/recaps/Session 27.md",
          sourceArtifactSha256: "sha256:session-27",
          sourceArtifactId: null,
        }),
      );
    });
    const forwarded = onGraphAuthoringSelection.mock.calls.at(-1)?.[0];
    expect(forwarded?.sourceSpanRefId).toBeUndefined();
  });

  it("does not render graphId by default even when graphId is passed", async () => {
    render(
      <GraphProjectionReader
        markdown="The gang arrived at the gate."
        nodeViews={{}}
        sourceSpans={[]}
        graphId="longmont-c2:preview-union-supergraph"
      />,
    );

    await waitFor(() => {
      expect(screen.getByText(/The gang arrived/)).toBeInTheDocument();
    });
    expect(document.querySelector(".union-supergraph-graph-id")).not.toBeInTheDocument();
  });

  it("renders graphId when showGraphId is enabled", async () => {
    render(
      <GraphProjectionReader
        markdown="The gang arrived at the gate."
        nodeViews={{}}
        sourceSpans={[]}
        graphId="longmont-c2:preview-union-supergraph"
        showGraphId
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("longmont-c2:preview-union-supergraph")).toBeInTheDocument();
    });
    expect(document.querySelector(".union-supergraph-graph-id")).toBeInTheDocument();
  });

  it("uses contained document scroll by default", async () => {
    render(
      <GraphProjectionReader
        markdown="The gang arrived at the gate."
        nodeViews={{}}
        sourceSpans={[]}
        documentLabel="Projected recap"
      />,
    );

    await waitFor(() => {
      expect(screen.getByLabelText("Projected recap")).toBeInTheDocument();
    });
    expect(screen.getByLabelText("Projected recap")).not.toHaveClass(
      "recap-reader-document--page-scroll",
    );
  });

  it("supports page scroll mode for embedded workbench readers", async () => {
    render(
      <GraphProjectionReader
        markdown="The gang arrived at the gate."
        nodeViews={{}}
        sourceSpans={[]}
        documentLabel="Live run prose"
        documentScroll="page"
      />,
    );

    await waitFor(() => {
      expect(screen.getByLabelText("Live run prose")).toBeInTheDocument();
    });
    expect(screen.getByLabelText("Live run prose")).toHaveClass(
      "recap-reader-document--page-scroll",
    );
  });
});


it("preserves producer-owned frontmatter only when explicitly requested, including policy changes", async () => {
  const markdown = "---\nnormalization_schema: unknown_story\nstory_fact: The gate is red\n---\n\nMara is here.";
  const props = { markdown, nodeViews: {}, sourceSpans: [] };
  const ui = render(<GraphProjectionReader {...props} />);
  expect(document.querySelector(".union-supergraph-tiptap-reader")?.textContent).not.toContain("The gate is red");
  ui.rerender(<GraphProjectionReader {...props} frontmatterPolicy="preserve" />);
  expect(await screen.findByText(/The gate is red/)).toBeInTheDocument();
  ui.rerender(<GraphProjectionReader {...props} />);
  expect(document.querySelector(".union-supergraph-tiptap-reader")?.textContent).not.toContain("The gate is red");
  expect(screen.getByText("Mara is here.")).toBeInTheDocument();
});
