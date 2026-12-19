import { WorldAgentConversationProvider, usePublishWorldPlayConversation, useDiscussionOrigin } from "../../agentInteraction/WorldAgentConversation";
import { addPlayWorldContext } from "./addPlayWorldContext";
import { webcrypto } from "node:crypto";
import { act, fireEvent, render as rtlRender, screen, waitFor, type RenderOptions } from "@testing-library/react";
import type { ReactElement } from "react";
import { useState } from "react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { contentSha256 } from "../playRunEffectiveContent";
import type { PlayRunContent } from "../playRunContentTypes";
import { writePlayRunContentJournal } from "./playRunContentJournal";
import { PlaySessionContentEditor } from "./PlaySessionContentEditor";
import { SurfaceContextHost, SurfaceContextProvider } from "../../surfaceInteraction/contextHost";
import { useSurfaceContributions } from "../../surfaceInteraction/contextHost/useSurfaceContext";
import { AgentInteractionProvider } from "../../agentInteraction/AgentInteractionProvider";
import * as liveApi from "../../api/liveApi";
import * as hostedAuth from "../../auth/HostedAuthGate";

vi.mock("../../graphLens/NativeGraphInspection", () => ({
  NativeGraphInspection: ({ onChoose }: { onChoose: (pin: unknown, nodeId: string, label: string) => void }) => <>
    <button onClick={() => onChoose({ managed_world_id: "other", scope_mode: "world", campaign_id: null }, "loc:edge", "Edge")}>Other World</button>
    <button onClick={() => onChoose({ managed_world_id: "world", scope_mode: "world", campaign_id: null }, "loc:edge", "Edge")}>Choose Edge</button>
  </>,
}));

const visualFailure = vi.hoisted(() => ({ enabled: false }));
vi.mock("./PlaySessionVisualEditor", async importOriginal => {
  const actual = await importOriginal<typeof import("./PlaySessionVisualEditor")>();
  return { PlaySessionVisualEditor: (props: Parameters<typeof actual.PlaySessionVisualEditor>[0]) => {
    if (visualFailure.enabled) throw new Error("Fixture editor render failure");
    return <actual.PlaySessionVisualEditor {...props} />;
  } };
});

const mediaWizardCapture = vi.hoisted(() => ({ props: null as any }));
vi.mock("../../media/MediaImageWizard", () => ({ MediaImageWizard: (props: any) => { mediaWizardCapture.props = props; return <div aria-label="Synthetic Image Studio" />; } }));
afterEach(() => vi.restoreAllMocks());

function render(ui: ReactElement, options?: Omit<RenderOptions, "wrapper">) {
  return rtlRender(ui, { ...options, wrapper: ({ children }) => <AgentInteractionProvider><SurfaceContextProvider><SurfaceContextHost />{children}</SurfaceContextProvider></AgentInteractionProvider> });
}

vi.mock("../../api/playRunContentApi", () => ({ getWorldPlayRunContent: vi.fn(), getWorldPlayRunContentCommand: vi.fn(), putWorldPlayRunContentCommand: vi.fn() }));

const identity = { worldId: "world", runId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  origin: { playable_artifact_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", playable_revision: 1,
    playable_work_revision_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc", playable_content_sha256: "" } };
const sceneHeading = "<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n### Gate\n";
let content: PlayRunContent;

beforeEach(async () => {
  vi.stubGlobal("crypto", webcrypto);
  window.localStorage.clear();
  const markdown = sceneHeading + "\nOriginal prose.\n";
  identity.origin.playable_content_sha256 = await contentSha256(markdown);
  content = { schema_version: "dmb_world_play_run_content_v1", world_id: identity.worldId, run_id: identity.runId,
    origin: identity.origin, source: "pinned", edition_revision: 0, edition_revision_id: null, markdown,
    content_sha256: await contentSha256(markdown), structure_sha256: "e".repeat(64), committed_at: "2026-10-18T00:00:00Z", observed_run_revision: 1 };
});

function InlineEditor({ content, sceneId = "scene:gate", images = false }: { content: PlayRunContent; sceneId?: string; images?: boolean }) {
  const [target, setTarget] = useState<HTMLDivElement | null>(null);
  const [planSlot, setPlanSlot] = useState<HTMLDivElement | null>(null);
  const [imagesSlot, setImagesSlot] = useState<HTMLDivElement | null>(null);
  return <>
    {images && <div ref={setImagesSlot} />}
    <div ref={setPlanSlot} />
    <div data-scene-id={sceneId} ref={setTarget} />
    <div className="play-inline-scene-reader">Read scene</div>
    <PlaySessionContentEditor content={content} currentSceneId={sceneId} displayedSceneId={sceneId}
      bodyTarget={target} planContextTarget={planSlot} imagesSlot={imagesSlot} onAcceptedContent={vi.fn()} onUnsubmittedChange={vi.fn()} />
  </>;
}

describe("Inline Play card editor", () => {
  it("keeps the navbar contribution stable until the save status or Run changes", async () => {
    const updates = new Set();
    function Probe() {
      const entry = useSurfaceContributions()["play-editor-context"];
      if (entry) updates.add(entry);
      return null;
    }
    const view = (value: PlayRunContent) => <><Probe /><InlineEditor content={value} /></>;
    const mounted = render(view(content));
    expect(await screen.findByText("Saved")).toBeInTheDocument();
    updates.clear();
    for (let i = 0; i < 10; i++) mounted.rerender(view({ ...content, origin: { ...content.origin } }));
    expect(updates.size).toBe(1);
    mounted.rerender(view({ ...content, run_id: "dddddddd-dddd-4ddd-8ddd-dddddddddddd" }));
    expect(updates.size).toBeGreaterThan(1);
  });

  it("treats an existing Plan context reference as a no-op", () => {
    const markdown = "Location: [Edge](#dmb-ref:graph-node:loc:edge)\n\n" + content.markdown;
    expect(addPlayWorldContext(markdown, { nodeId: "loc:edge", label: "Edge", role: "Location" })).toBe(markdown);
  });

  it("deduplicates explicit Scene context even when it follows prose", () => {
    const markdown = content.markdown + "\nLocation: [Edge](#dmb-ref:graph-node:loc:edge)\n";
    expect(addPlayWorldContext(markdown, { nodeId: "loc:edge", label: "Edge", role: "Location" }, "scene:gate")).toBe(markdown);
  });

  it("adds Plan context through the session writer and rejects another World", async () => {
    const user = userEvent.setup();
    const markdown = "---\ntitle: Session\n---\n" + content.markdown;
    const rich = { ...content, markdown, content_sha256: await contentSha256(markdown) };
    const { putWorldPlayRunContentCommand } = await import("../../api/playRunContentApi");
    vi.mocked(putWorldPlayRunContentCommand).mockClear().mockImplementation(() => new Promise(() => undefined));
    render(<InlineEditor content={rich} />);
    await user.click(screen.getByRole("button", { name: "Add World reference" }));
    await user.click(screen.getByRole("button", { name: "Other World" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Choose an object from this session’s World.");
    expect(putWorldPlayRunContentCommand).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Choose Edge" }));
    await waitFor(() => expect(putWorldPlayRunContentCommand).toHaveBeenCalledWith(identity.runId, identity.worldId,
      expect.any(String), expect.objectContaining({ markdown: markdown.replace(sceneHeading, "Location: [Edge](#dmb-ref:graph-node:loc:edge)\n\n" + sceneHeading) })));
  });

  it("keeps the reader available after an editor render failure and retries the same scene", async () => {
    const { putWorldPlayRunContentCommand } = await import("../../api/playRunContentApi");
    vi.mocked(putWorldPlayRunContentCommand).mockClear();
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    visualFailure.enabled = true;
    try {
      render(<InlineEditor content={content} />);
      fireEvent.click(screen.getByText("Read scene"));
      expect(await screen.findByRole("alert")).toHaveTextContent("Could not load scene editor.");
      expect(screen.getByText("Read scene")).toBeVisible();
      expect(putWorldPlayRunContentCommand).not.toHaveBeenCalled();
      visualFailure.enabled = false;
      fireEvent.click(screen.getByRole("button", { name: "Retry scene editor" }));
      expect(await screen.findByRole("textbox", { name: "Scene text" })).toHaveTextContent("Original prose.");
      expect(putWorldPlayRunContentCommand).not.toHaveBeenCalled();
    } finally {
      visualFailure.enabled = false;
    }
  });

  it("edits Read Aloud prose in place and saves the block intact", async () => {
    const markdown = sceneHeading + "\n> [!READ-ALOUD]\n> The road to Edge was narrow.\n";
    const rich = { ...content, markdown, content_sha256: await contentSha256(markdown) };
    const { putWorldPlayRunContentCommand } = await import("../../api/playRunContentApi");
    vi.mocked(putWorldPlayRunContentCommand).mockClear().mockImplementation(() => new Promise(() => undefined));
    render(<InlineEditor content={rich} />);
    fireEvent.click(screen.getByText("Read scene"));
    const surface = await screen.findByTestId("play-session-copy-visual");
    const tiptap = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
    let end = 0;
    tiptap.state.doc.descendants((node, position) => {
      if (node.isText && node.text?.includes("The road to Edge")) end = position + node.nodeSize;
    });
    expect(end).toBeGreaterThan(0);
    act(() => { tiptap.commands.insertContentAt(end, " Mist rises."); });
    await waitFor(() => expect(putWorldPlayRunContentCommand).toHaveBeenCalledWith(identity.runId, identity.worldId,
      expect.any(String), expect.objectContaining({ markdown: expect.stringContaining("> [!READ-ALOUD]\n> The road to Edge was narrow. Mist rises.") })));
  });

  it("reads only the displayed unsaved scene and retires it when Run context disappears", async () => {
    let registration!:ReturnType<typeof useDiscussionOrigin>;
    let account = "local";
    const auth = vi.spyOn(hostedAuth,"useHostedAuthStatus").mockReturnValue({
      status:"local_operator",subject:null,displayName:null,
    });
    function Probe({admitted}:{admitted:boolean}) {
      usePublishWorldPlayConversation(admitted ? {worldId:"world",runId:identity.runId,runRevision:1,
        sceneId:"scene:gate",beatId:null,surfaceInstanceId:"run"} : null);
      registration = useDiscussionOrigin("play",account,"world");
      return null;
    }
    const markdown = content.markdown + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:hall -->\n### Hall\n\nOther scene.\n";
    const rich = {...content,markdown,content_sha256:await contentSha256(markdown)};
    const view = (admitted:boolean) => <WorldAgentConversationProvider worldId="world">
      <InlineEditor content={rich}/><Probe admitted={admitted}/>
    </WorldAgentConversationProvider>;
    const host = render(view(true));
    await userEvent.click(screen.getByText("Read scene"));
    await screen.findByRole("textbox",{name:"Scene text"});
    expect(registration.draftReader).toBeUndefined();
    const node = screen.getByTestId("play-session-copy-visual").querySelector(".ProseMirror");
    const editor = (node as HTMLElement & {editor:import("@tiptap/core").Editor}).editor;
    act(() => { editor.commands.insertContentAt(editor.state.doc.content.size-1," New clue."); });
    const original = registration.draftReader!;
    expect(original.read()?.text).toBe("Original prose. New clue.");
    act(() => { editor.commands.setTextSelection({from:1,to:9}); });
    expect(original.read()).toBeNull();
    const selected = registration.draftReader!;
    expect(selected.read()?.selection).toBe("Original");
    host.rerender(view(false));
    expect(selected.read()).toBeNull();
    expect(registration.draftReader).toBeUndefined();
    expect(original.read()).toBeNull();
    host.rerender(view(true));
    expect(original.read()).toBeNull();
    const restored = registration.draftReader!;
    expect(restored.read()?.text).toContain("New clue.");
    auth.mockReturnValue({status:"authenticated",subject:"other",displayName:null});
    account = "user:other";
    host.rerender(view(true));
    expect(restored.read()).toBeNull();
    expect(registration.draftReader).toBeUndefined();
    expect(node).toBeInTheDocument();
    act(() => { editor.commands.insertContentAt(editor.state.doc.content.size-1," Other user's note."); });
    auth.mockReturnValue({status:"local_operator",subject:null,displayName:null});
    account = "local";
    host.rerender(view(true));
    expect(registration.draftReader).toBeUndefined();
    expect(restored.read()).toBeNull();
    fireEvent.keyDown(node!,{key:"Escape"});
    await waitFor(() => expect(node).not.toBeInTheDocument());
    await userEvent.click(screen.getByText("Read scene"));
    const reopened = await screen.findByRole("textbox",{name:"Scene text"});
    expect(reopened).toHaveTextContent("Other user's note.");
    expect(registration.draftReader).toBeUndefined();
  });

  it("opens a scene and saves its prose without changing the context, decisions, or neighboring cards", async () => {
    const user = userEvent.setup();
    const prefix = '---\r\ntitle: Session\r\n---\r\n' + sceneHeading +
      '\nLocation: [Edge](#dmb-ref:graph-node:loc:edge)\n';
    const suffix = '<!-- dmb-playable-element:v2 kind=choice id=choice:open scene=scene:gate -->\n#### Continue\n\n' +
      '<!-- dmb-playable-element:v2 kind=scene id=scene:hall -->\n### Hall\n\nUnused card.\n';
    const markdown = prefix + "\nOriginal prose.\n\n" + suffix;
    const rich = { ...content, markdown, content_sha256: await contentSha256(markdown) };
    const { putWorldPlayRunContentCommand } = await import("../../api/playRunContentApi");
    vi.mocked(putWorldPlayRunContentCommand).mockClear().mockImplementation(() => new Promise(() => undefined));
    render(<InlineEditor content={rich} />);
    await user.click(screen.getByText("Read scene"));
    const editor = await screen.findByRole("textbox", { name: "Scene text" });
    expect(editor).toHaveTextContent("Original prose.");
    expect(editor).not.toHaveTextContent("Edge");
    expect(editor).not.toHaveTextContent("Unused card");
    expect(screen.queryByRole("button", { name: "Edit session" })).not.toBeInTheDocument();
    expect(putWorldPlayRunContentCommand).not.toHaveBeenCalled();
    const surface = screen.getByTestId("play-session-copy-visual");
    const tiptap = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
    const parse = vi.spyOn(await import("./playInlineSceneBody"), "playInlineSceneBody");
    act(() => { tiptap.commands.insertContentAt(tiptap.state.doc.content.size - 1, " A new clue."); });
    expect(screen.getByText(/Unsaved changes/)).toBeInTheDocument();
    const updated = prefix + "\nOriginal prose. A new clue.\n\n" + suffix;
    await waitFor(() => expect(putWorldPlayRunContentCommand).toHaveBeenCalledWith(identity.runId, identity.worldId,
      expect.any(String), expect.objectContaining({ markdown: updated })));
    expect(parse.mock.calls.filter(([source]) => source === updated)).toHaveLength(1);
  });

  it("blocks an edit that would move prose outside its scene", async () => {
    const { putWorldPlayRunContentCommand } = await import("../../api/playRunContentApi");
    vi.mocked(putWorldPlayRunContentCommand).mockClear();
    render(<InlineEditor content={content} />);
    fireEvent.click(screen.getByText("Read scene"));
    const surface = await screen.findByTestId("play-session-copy-visual");
    const tiptap = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
    act(() => { tiptap.commands.insertContentAt(tiptap.state.doc.content.size, {
      type: "heading", attrs: { level: 2 }, content: [{ type: "text", text: "Document heading" }],
    }); });
    expect(await screen.findByText("Keep document-level headings and scene structure outside the scene text.")).toBeInTheDocument();
    expect(putWorldPlayRunContentCommand).not.toHaveBeenCalled();
  });

  it("recovers the inline editor from its durable local draft", async () => {
    const recovered = sceneHeading + "\nRecovered prose from the local journal.\n";
    writePlayRunContentJournal(identity, { schema_version: "dmb_play_run_content_journal_v1", identity, accepted: content,
      draft_markdown: recovered, draft_generation: 1, pending: null });
    render(<InlineEditor content={content} />);
    fireEvent.click(await screen.findByLabelText("Scene body. Press Enter to edit."));
    expect(await screen.findByText("Recovered prose from the local journal.")).toBeInTheDocument();
    expect(screen.queryByText("Original prose.")).not.toBeInTheDocument();
  });

  it("retains a conflicting local card until the user accepts the latest saved version", async () => {
    const localDraft = sceneHeading + "\nMy reviewed local draft.\n";
    const markdown = sceneHeading + "\nLatest remote version.\n";
    const latest: PlayRunContent = { ...content, source: "edition", edition_revision: 2,
      edition_revision_id: "dddddddd-dddd-4ddd-8ddd-dddddddddddd", markdown,
      content_sha256: await contentSha256(markdown), committed_at: "2026-10-18T02:00:00Z" };
    writePlayRunContentJournal(identity, { schema_version: "dmb_play_run_content_journal_v1", identity, accepted: content,
      draft_markdown: localDraft, draft_generation: 1, pending: null });
    const user = userEvent.setup();
    render(<InlineEditor content={latest} />);
    expect(await screen.findByText("Another saved version needs review")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Read scene"));
    expect(await screen.findByText("My reviewed local draft.", { selector: ".ProseMirror p" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Use latest and discard my draft" }));
    expect(await screen.findByText("Latest remote version.")).toBeInTheDocument();
  });
});

it("places a library image from the Play Toolbox only through its session-copy writer", async () => {
  const assetId = "ac6c15cc-8c68-4732-8ae2-d9f3f051393a";
  vi.spyOn(liveApi, "authenticatedApiFetch").mockResolvedValue({ response: Response.json({ asset_id: assetId, state: "ready" }), csrf: null, requestEpoch: 0 });
  const planWriter = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
  const { putWorldPlayRunContentCommand } = await import("../../api/playRunContentApi");
  vi.mocked(putWorldPlayRunContentCommand).mockClear().mockImplementation(() => new Promise(() => undefined));
  const mounted = render(<InlineEditor images content={content} />);

  const surface = await screen.findByTestId("play-session-copy-visual");
  expect(await screen.findByLabelText("Image Studio · session copy")).toBeInTheDocument();
  const editor = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
  vi.spyOn(editor.view, "posAtCoords").mockReturnValue({ pos: editor.state.doc.content.size - 1, inside: 0 });
  expect(mediaWizardCapture.props.initialView).toBe("library");
  const placing = mediaWizardCapture.props.onChoose({ asset_id: assetId, state: "ready" }, { prompt: "Saved map" }, { mode: "click", signal: new AbortController().signal });
  fireEvent.pointerUp(editor.view.dom, { clientX: 10, clientY: 10 });
  await act(async () => { await placing; });
  expect(screen.queryByLabelText("Image Studio · session copy")).not.toBeInTheDocument();
  await waitFor(() => expect(putWorldPlayRunContentCommand).toHaveBeenCalledWith(identity.runId, identity.worldId, expect.any(String), expect.objectContaining({ expected_origin: identity.origin, markdown: expect.stringContaining(`dmb-media:${assetId}`) })));
  expect(planWriter).not.toHaveBeenCalled();expect(content.markdown).not.toContain('dmb-media:');
  mounted.unmount();
});

it("closes Image Studio when the Play scene target changes", async () => {
  const mounted = render(<InlineEditor images content={content} />);
  expect(await screen.findByLabelText("Image Studio · session copy")).toBeInTheDocument();
  mounted.rerender(<InlineEditor images content={content} sceneId="scene:other" />);
  expect(screen.queryByLabelText("Image Studio · session copy")).not.toBeInTheDocument();
});
