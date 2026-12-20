import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Extension } from "@tiptap/core";
import type { Content } from "@tiptap/core";
import type { Editor } from "@tiptap/core";
import { DOMParser } from "@tiptap/pm/model";
import { describe, expect, it, vi } from "vitest";

import { MarkdownEditorCore } from "./MarkdownEditorCore";
import {
  PLAYABLE_ELEMENT_ID_HTML_ATTR,
  PLAYABLE_ELEMENT_KIND_HTML_ATTR,
} from "./playable/playableElementIdentity";

const starterContent: Content = {
  type: "doc",
  content: [
    { type: "heading", attrs: { level: 1 }, content: [{ type: "text", text: "Starter" }] },
    { type: "paragraph", content: [{ type: "text", text: "Editable body." }] },
  ],
};

describe("MarkdownEditorCore", () => {
  it.each(["shiftKey", "ctrlKey"])("continues headings but preserves inline paragraph breaks with %s", async modifier => {
    const change = vi.fn<(editor: Editor | null) => void>();
    render(<MarkdownEditorCore content={starterContent} onEditorChange={change} />);
    await waitFor(() => expect(change).toHaveBeenCalled());
    const editor = change.mock.calls.at(-1)?.[0]!;
    editor.view.setProps({handleScrollToSelection: () => true});
    act(() => { editor.commands.setTextSelection(8); });
    const newline = () => fireEvent.keyDown(editor.view.dom, {key:"Enter", code:"Enter", [modifier]:true});
    newline();
    expect(editor.state.selection.$from.parent.type.name).toBe("paragraph");
    act(() => { editor.commands.insertContent("First"); });
    newline();
    expect(editor.state.selection.$from.nodeBefore?.type.name).toBe("hardBreak");
  });

  it("inserts Read Aloud at a right-click location without replacing the selected text", async () => {
    const change = vi.fn<(editor: Editor | null) => void>();
    const { container } = render(<MarkdownEditorCore content={starterContent} editorBlockContextMenu onEditorChange={change} />);
    await waitFor(() => expect(change).toHaveBeenCalled());
    const editor = change.mock.calls.at(-1)?.[0]!;
    const target = container.querySelector(".ProseMirror p")!;
    vi.spyOn(editor.view, "posAtCoords").mockReturnValue({ pos: editor.state.doc.content.size - 1, inside: 0 });
    const rightClick = () => fireEvent.contextMenu(target, { clientX: 30, clientY: 40 });
    act(() => { editor.commands.setTextSelection({ from: 1, to: 5 }); });
    expect(rightClick()).toBe(false);
    fireEvent.keyDown(screen.getByRole("menuitem", { name: /Blocks/ }), { key: "Escape" });
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    vi.spyOn(editor.view, "coordsAtPos").mockReturnValue({ left: 30, right: 30, top: 20, bottom: 40 });
    fireEvent.keyDown(target, { key: "F10", shiftKey: true });
    const blocks = screen.getByRole("menuitem", { name: /Blocks/ });
    expect(blocks).toHaveFocus();
    fireEvent.keyDown(blocks, { key: "ArrowRight" });
    const readAloud = screen.getByRole("menuitem", { name: /Insert read aloud block/i });
    expect(readAloud).toHaveFocus();
    fireEvent.keyDown(readAloud, { key: "ArrowDown" });
    const gmNote = screen.getByRole("menuitem", { name: /Insert GM note block/i });
    expect(gmNote).toHaveFocus();
    fireEvent.keyDown(gmNote, { key: "ArrowLeft" });
    expect(blocks).toHaveFocus();
    expect(screen.queryByRole("group", { name: "Block types" })).not.toBeInTheDocument();
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    rightClick();
    expect(screen.getByRole("menuitem")).toHaveFocus();
    fireEvent.click(screen.getByRole("menuitem", { name: /Blocks/ }));
    expect(screen.getByRole("group", { name: "Block types" })).toBeVisible();
    fireEvent.click(screen.getByRole("menuitem", { name: /Insert read aloud block/i }));
    expect(editor.getJSON().content).toMatchObject([
      ...((starterContent as { content: unknown[] }).content),
      expect.objectContaining({ type: "callout", attrs: expect.objectContaining({ kind: "read-aloud" }) }),
    ]);
  });

  it("discards a context menu when the document or editability changes", async () => {
    const change = vi.fn<(editor: Editor | null) => void>();
    const core = (editable: boolean) => <MarkdownEditorCore content={starterContent} editorBlockContextMenu
      editable={editable} onEditorChange={change} />;
    const { container, rerender } = render(core(true));
    await waitFor(() => expect(change).toHaveBeenCalled());
    const editor = change.mock.calls.at(-1)?.[0]!;
    vi.spyOn(editor.view, "posAtCoords").mockReturnValue({ pos: 2, inside: 0 });
    const open = () => fireEvent.contextMenu(container.querySelector(".ProseMirror p")!);
    open();
    expect(screen.getByRole("menu")).toBeVisible();
    rerender(core(false));
    rerender(core(true));
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    open();
    act(() => { editor.commands.insertContent("New "); });
    const updated = editor.getJSON();
    fireEvent.click(screen.getByRole("menuitem", { name: /Blocks/ }));
    expect(screen.getByRole("group", { name: "Block types" })).toBeVisible();
    fireEvent.click(screen.getByRole("menuitem", { name: /Insert read aloud block/i }));
    expect(editor.getJSON()).toEqual(updated);
  });

  it("leaves the native context menu available for read-only content", async () => {
    const { container } = render(<MarkdownEditorCore content={starterContent} editorBlockContextMenu editable={false} />);
    await waitFor(() => expect(container.querySelector(".ProseMirror p")).toBeInTheDocument());
    expect(fireEvent.contextMenu(container.querySelector(".ProseMirror p")!)).toBe(true);
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("mounts with content and exposes editor via onEditorChange", async () => {
    const handleEditorChange = vi.fn<(editor: Editor | null) => void>();

    render(
      <MarkdownEditorCore
        content={starterContent}
        onEditorChange={handleEditorChange}
        dataTestId="markdown-editor-core"
      />,
    );

    await waitFor(() => {
      expect(handleEditorChange).toHaveBeenCalledWith(expect.objectContaining({
        isEditable: true,
      }));
    });

    const editor = handleEditorChange.mock.calls.at(-1)?.[0];
    expect(editor?.getJSON()).toMatchObject({
      type: "doc",
      content: expect.arrayContaining([
        expect.objectContaining({ type: "heading" }),
      ]),
    });
  });

  it("fires onUpdate when content changes", async () => {
    const handleUpdate = vi.fn();
    let editor: Editor | null = null;

    render(
      <MarkdownEditorCore
        content={starterContent}
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
        onUpdate={handleUpdate}
      />,
    );

    await waitFor(() => expect(editor).not.toBeNull());

    act(() => {
      editor?.commands.setContent(
        {
          type: "doc",
          content: [{ type: "paragraph", content: [{ type: "text", text: "Updated text." }] }],
        },
        true,
      );
    });

    await waitFor(() => {
      expect(handleUpdate).toHaveBeenCalled();
    });
    const [json, , meta] = handleUpdate.mock.calls.at(-1) ?? [];
    expect(JSON.stringify(json)).toContain("Updated text.");
    expect(meta).toEqual({ programmatic: false });
  });

  it("does not emit an update on mount and reports the first user edit", async () => {
    const handleUpdate = vi.fn();
    let editor: Editor | null = null;

    render(
      <MarkdownEditorCore
        content={starterContent}
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
        onUpdate={handleUpdate}
      />,
    );

    await waitFor(() => expect(editor).not.toBeNull());

    await act(async () => { await Promise.resolve(); });
    expect(handleUpdate).not.toHaveBeenCalled();

    act(() => {
      editor?.commands.insertContent("User edit.");
    });

    await waitFor(() => {
      expect(handleUpdate).toHaveBeenCalledTimes(1);
    });
    expect(handleUpdate.mock.calls[0]?.[2]).toEqual({ programmatic: false });
  });

  it("marks the first real user transaction as non-programmatic after idle mount", async () => {
    const handleUpdate = vi.fn();
    let editor: Editor | null = null;

    render(
      <MarkdownEditorCore
        content={starterContent}
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
        onUpdate={handleUpdate}
      />,
    );

    await waitFor(() => expect(editor).not.toBeNull());
    // Allow the hydration microtask to clear before the user edit.
    await act(async () => {
      await Promise.resolve();
    });
    const callsBeforeEdit = handleUpdate.mock.calls.length;

    act(() => {
      editor?.commands.insertContent(" pasted");
    });

    await waitFor(() => {
      expect(handleUpdate.mock.calls.length).toBeGreaterThan(callsBeforeEdit);
    });
    const userCalls = handleUpdate.mock.calls.slice(callsBeforeEdit);
    expect(userCalls).toHaveLength(1);
    expect(userCalls[0]?.[2]).toEqual({ programmatic: false });
    expect(JSON.stringify(userCalls[0]?.[0])).toContain("pasted");
  });

  it("toggles editor.isEditable when editable prop changes", async () => {
    let editor: Editor | null = null;
    const { rerender } = render(
      <MarkdownEditorCore
        content={starterContent}
        editable
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
      />,
    );

    await waitFor(() => expect(editor?.isEditable).toBe(true));

    rerender(
      <MarkdownEditorCore
        content={starterContent}
        editable={false}
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
      />,
    );

    await waitFor(() => expect(editor?.isEditable).toBe(false));
  });

  it("accepts additional extensions", async () => {
    const TestMarker = Extension.create({
      name: "testMarker",
    });
    let editor: Editor | null = null;

    render(
      <MarkdownEditorCore
        content={starterContent}
        extensions={[TestMarker]}
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
      />,
    );

    await waitFor(() => expect(editor).not.toBeNull());
    expect(editor?.extensionManager.extensions.some((extension) => extension.name === "testMarker")).toBe(true);
  });

  it("reloads content when documentKey changes", async () => {
    let editor: Editor | null = null;
    const replacement: Content = {
      type: "doc",
      content: [{ type: "paragraph", content: [{ type: "text", text: "A plain imported plan." }] }],
    };

    const { rerender } = render(
      <MarkdownEditorCore
        content={starterContent}
        documentKey="doc:1"
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
      />,
    );

    await waitFor(() => expect(editor).not.toBeNull());
    expect(editor?.getText()).toContain("Editable body.");

    rerender(
      <MarkdownEditorCore
        content={replacement}
        documentKey="doc:2"
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
      />,
    );

    await waitFor(() => {
      expect(editor?.getText()).toContain("A plain imported plan.");
    });
  });

  it("preserves optional playable heading attrs without changing ordinary headings", async () => {
    let editor: Editor | null = null;
    render(
      <MarkdownEditorCore
        content={{
          type: "doc",
          content: [
            {
              type: "heading",
              attrs: { level: 2, playableElementKind: "scene", playableElementId: "scene:arrival" },
              content: [{ type: "text", text: "Arrival" }],
            },
            {
              type: "heading",
              attrs: { level: 2 },
              content: [{ type: "text", text: "Ordinary" }],
            },
          ],
        }}
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
      />,
    );
    await waitFor(() => expect(editor).not.toBeNull());
    const headings: Array<Record<string, unknown>> = [];
    editor?.state.doc.descendants((node) => {
      if (node.type.name === "heading") headings.push(node.attrs as Record<string, unknown>);
    });
    expect(headings[0]).toMatchObject({
      level: 2,
      playableElementKind: "scene",
      playableElementId: "scene:arrival",
    });
    expect(headings[1]?.playableElementKind ?? null).toBeNull();
    expect(headings[1]?.playableElementId ?? null).toBeNull();
  });

  it("re-keys a heading duplicated through the clipboard HTML serialize/parse path", async () => {
    let editor: Editor | null = null;
    render(
      <MarkdownEditorCore
        content={{
          type: "doc",
          content: [
            {
              type: "heading",
              attrs: { level: 2, playableElementKind: "scene", playableElementId: "scene:arrival" },
              content: [{ type: "text", text: "Arrival" }],
            },
          ],
        }}
        onEditorChange={(nextEditor) => { editor = nextEditor; }}
      />,
    );
    await waitFor(() => expect(editor).not.toBeNull());

    const clipboard = editor!.view.serializeForClipboard(editor!.state.doc.slice(0));
    const html = clipboard.dom.innerHTML;
    expect(html).toContain(`${PLAYABLE_ELEMENT_KIND_HTML_ATTR}="scene"`);
    expect(html).toContain(`${PLAYABLE_ELEMENT_ID_HTML_ATTR}="scene:arrival"`);

    const wrapper = document.createElement("div");
    wrapper.innerHTML = html;
    const parsed = DOMParser.fromSchema(editor!.schema).parseSlice(wrapper);
    expect(parsed.content.childCount).toBeGreaterThan(0);
    parsed.content.descendants((node) => {
      if (node.type.name !== "heading") return;
      expect(node.attrs.playableElementKind).toBe("scene");
      expect(node.attrs.playableElementId).toBe("scene:arrival");
    });

    act(() => {
      editor!.view.dispatch(editor!.state.tr.insert(editor!.state.doc.content.size, parsed.content));
    });

    const ids: string[] = [];
    editor!.state.doc.descendants((node) => {
      if (node.type.name === "heading" && typeof node.attrs.playableElementId === "string") {
        ids.push(node.attrs.playableElementId);
      }
    });
    expect(ids).toHaveLength(2);
    expect(ids[0]).toBe("scene:arrival");
    expect(ids[1]).not.toBe("scene:arrival");
    expect(ids[1]).toMatch(/^scene:/);
  });
});
