import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { StrictMode, useMemo, useState, type ReactNode } from "react";
import { webcrypto } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeAll, expect, it, vi } from "vitest";
import { Editor } from "@tiptap/core";

import * as liveApi from "../api/liveApi";
import * as conversationLibrary from "../api/conversationLibraryApi";
import * as projection from "./components/WorldPlanCardProjection";
import * as planEdit from "./agentEdit/planAgentEditProposal";
import type { WorldOwnedPlanRecordV2 } from "../api/types";
import { SelectedWorldProvider, useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { AgentInteractionProvider } from "../agentInteraction/AgentInteractionProvider";
import { useAgentInteraction } from "../agentInteraction/useAgentInteraction";
import { AgentInteractionChrome } from "../agentInteraction/AgentInteractionChrome";
import { WorldAgentConversation, WorldAgentConversationProvider, usePublishWorldPlayConversation } from "../agentInteraction/WorldAgentConversation";
import { usePublishAgentSurfaceContext } from "../agentInteraction/usePublishAgentSurfaceContext";
import { SurfaceContextProvider } from "../surfaceInteraction/contextHost";
import { setupPlanAuthoringIntegration } from "../test/planAuthoringIntegrationFixture";
import { AskPluginSlotProvider } from "../agentInteraction/AskPluginSlot";
import { activeThreadStorageKey, threadIndexStorageKey, threadStorageKey } from "../agentInteraction/agentInteractionStorage";
import { PlanSurfacePage } from "./PlanSurfacePage.testHost";
import { markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";
import { tiptapJsonToSemanticMarkdown } from "../tiptap/markdown/calloutMarkdown";
import { DEFAULT_MARKDOWN_EDITOR_EXTENSIONS } from "../tiptap/MarkdownEditorCore";
import {
  playableBodyProtectedStructureMatches,
  resolvePlayableBodyTarget,
} from "./agentEdit/planPlayableBodyTarget";

const capturedChrome = vi.hoisted(() => ({ editorTools: null as unknown }));

vi.mock("../chrome/AppChrome", async () => {
  const { SurfaceContextHost, SurfaceContextProvider } = await import("../surfaceInteraction/contextHost");
  return {
    AppChrome: ({ children, editorTools }: { children: ReactNode; editorTools?: unknown }) => {
      capturedChrome.editorTools = editorTools;
      const tools = editorTools as { tools?: { sections?: Array<{ id: string; actions?: Array<{ label: string; onClick: () => void; disabled?: boolean }> }> } } | null;
      return (
        <SurfaceContextProvider>
          <SurfaceContextHost />
          {tools?.tools?.sections?.flatMap((section) => section.actions ?? []).map((action) => (
            <button key={action.label} type="button" onClick={action.onClick} disabled={action.disabled}>{action.label}</button>
          ))}
          {children}
        </SurfaceContextProvider>
      );
    },
  };
});

const worldId = "world-reviewed-edit-integration";
const documentId = "saved-world-plan-reviewed-edit";
const initialMarkdown = "# Plan\n\nThe keeper waits beneath the black arch.\n";
const protectedScenePlanMarkdown = [
  "# ",
  "",
  "DOGFOOD REVISION CHECK — saved for source pin verification.",
  "",
  "The air carries a cool, earthy scent of damp stone, like a cellar after rain.",
  "",
  "# DOGFOOD DISPOSABLE — Plan-to-Play smoke test 2026-10-06",
  "",
  "<!-- dmb-playable-element:v2 kind=beat id=beat:dogfood-smoke beat_kind=spine -->",
  "## Smoke test",
  "",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:dogfood-smoke -->",
  "### Quiet test scene",
  "",
  "A clearly synthetic scene used only to verify the local Plan-to-Play path. No campaign canon.",
  "",
  "<!-- dmb-playable-element:v2 kind=choice id=choice:dogfood-smoke scene=scene:dogfood-smoke -->",
  "### What should happen?",
  "",
  "<!-- dmb-playable-element:v2 kind=option id=option:dogfood-continue -->",
  "- Continue the smoke test.",
  "",
].join("\n");
const multiParagraphProtectedScenePlanMarkdown = [
  "# Disposable card edit",
  "",
  "<!-- dmb-playable-element:v2 kind=beat id=beat:smoke beat_kind=spine -->",
  "## Smoke",
  "",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:smoke -->",
  "### Quiet scene",
  "",
  "Scene body.",
  "",
  "<!-- dmb-playable-element:v2 kind=choice id=choice:smoke scene=scene:smoke -->",
  "### Choose",
  "",
  "<!-- dmb-playable-element:v2 kind=option id=option:smoke -->",
  "- **Continue the smoke test.**",
  "",
  "  First option paragraph with [the guide](dmb-node:node:guide).",
  "",
  "  Second option paragraph.",
  "",
].join("\n");
const repositoryRoot = resolve(process.cwd(), "../..");
const session29Markdown = readFileSync(resolve(
  repositoryRoot,
  "corpus",
  "eldyrwild-markdown",
  "Longmont Campaign",
  "Campaign 2",
  "Session Prep",
  "Session 29 - Buddy Plan.md",
), "utf8");

function session29V2Markers(markdown: string): string[] {
  return Array.from(markdown.matchAll(/<!--\s*dmb-playable-element:v2[^\r\n]*?-->/g), (match) => match[0]);
}

function session29NodeLinks(markdown: string): string[] {
  return Array.from(markdown.matchAll(/\[[^\]]*\]\(dmb-node:[^)]+\)/g), (match) => match[0]);
}

function normalizeThematicBreakSpacing(markdown: string): string {
  return markdown.replace(/\n+(?=---(?:\r?\n|$))/g, "\n");
}

function selectedMarkdownSection(markdown: string, headingText: string): { fragment: string; replace: (replacement: string) => string } {
  const lines = markdown.split("\n");
  const offsets: number[] = [];
  const headings: Array<{ line: number; offset: number; level: number; text: string }> = [];
  let offset = 0;
  for (let line = 0; line < lines.length; line += 1) {
    offsets.push(offset);
    const match = /^(#{1,6})\s+(.+?)\s*$/.exec(lines[line]);
    if (match) headings.push({ line, offset, level: match[1].length, text: match[2] });
    offset += lines[line].length + 1;
  }
  const selected = headings.find((heading) => heading.text === headingText);
  if (!selected) throw new Error(`Session 29 heading not found: ${headingText}`);
  const nextPeer = headings.find((heading) => heading.offset > selected.offset && heading.level <= selected.level);
  const markerBefore = (line: number) => line > 0 && /<!--\s*dmb-playable-element:v2\b/.test(lines[line - 1]);
  const startLine = markerBefore(selected.line) ? selected.line - 1 : selected.line;
  let endLine = nextPeer ? (markerBefore(nextPeer.line) ? nextPeer.line - 1 : nextPeer.line) : lines.length;
  if (nextPeer) {
    while (endLine > startLine && !lines[endLine - 1]!.trim()) endLine -= 1;
    if (endLine > startLine && /^---+$/.test(lines[endLine - 1]!.trim())) {
      endLine -= 1;
    }
  }
  const start = offsets[startLine];
  const end = nextPeer ? offsets[endLine] : markdown.length;
  const fragment = markdown.slice(start, end);

  return {
    fragment,
    replace(replacement) {
      return `${markdown.slice(0, start)}${replacement}${markdown.slice(end)}`;
    },
  };
}

function reviseFirstSectionProse(fragment: string): string {
  const lines = fragment.split("\n");
  const headingLine = lines.findIndex((line) => /^#{1,6}\s+/.test(line));
  const proseLine = lines.findIndex((line, index) => index > headingLine
    && line.trim()
    && !/^#{1,6}\s+/.test(line)
    && !/^<!--/.test(line.trim())
    && !/^>/.test(line.trim())
    && !/^---+$/.test(line.trim()));
  if (proseLine < 0) throw new Error("Session 29 target section has no prose to revise.");
  lines[proseLine] = `${lines[proseLine]} [reviewed section detail]`;
  return lines.join("\n");
}

const liveApplyScenarios = [
  [
    "plain prose",
    "Opening image: three lantern flashes ripple across the eastern ridge. The scouts have returned, but no one will explain why they were silent.",
    "A lone watcher keeps vigil above the marsh.",
    "A lone watcher keeps vigil above the marsh.",
  ],
  [
    "canonical READ-ALOUD callout",
    "Opening image: three lantern flashes ripple across the eastern ridge. The scouts have returned, but no one will explain why they were silent.",
    "> [!READ-ALOUD]\n> Three lantern flashes ripple across the eastern ridge. The scouts have returned, but no one will explain their silence. A cold wind threads through the camp, sharp against your skin.",
    "cold wind threads through the camp",
  ],
  [
    "plain root blockquote",
    "Opening image: three lantern flashes ripple across the eastern ridge.\n\n> A root-level witness keeps watch from the broken wall.\n",
    "A lone watcher keeps vigil above the marsh.",
    "A lone watcher keeps vigil above the marsh.",
    "Opening image: three lantern flashes ripple across the eastern ridge.A root-level witness keeps watch from the broken wall.",
  ],
] as const;
let savedMarkdown = initialMarkdown;
let savedRevision = 7;
let savedDigest = "b".repeat(64);

function planRecord(): WorldOwnedPlanRecordV2 {
  return {
    schema_version: "dmb_world_owned_plan_record_v2",
    scope_mode: "world",
    document_id: documentId,
    title: "Integration Plan",
    campaign_id: null,
    world_id: worldId,
    target_session: null,
    kind: "plan",
    target_relpath: `out/workspace/plan/${documentId}.md`,
    status: "active",
    content_status: "committed",
    revision: savedRevision,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

function managedContext() {
  return {
    schema_version: "dmb_managed_world_plan_context_v2" as const,
    scope_mode: "world" as const,
    world_id: worldId,
    campaign_id: null,
    session: null,
    authoritative: false as const,
    generated_at: "2026-01-01T00:00:00Z",
    derived_from: ["managed_world_container"],
    timeline: [] as [],
  };
}

function IntegrationPage() {
  const selected = useSelectedWorld();
  if (selected.kind !== "managed") return null;
  return (
    <AgentInteractionProvider>
      <AskPluginSlotProvider>
        <PlanSurfacePage />
        <ThreadSwitchControl />
        <AgentInteractionChrome />
      </AskPluginSlotProvider>
    </AgentInteractionProvider>
  );
}

function CurrentIntegrationPage() {
  const selected = useSelectedWorld();
  if (selected.kind !== "managed") return null;
  return <AgentInteractionProvider><AskPluginSlotProvider>
    <WorldAgentConversationProvider worldId={selected.worldId}>
      <PlanSurfacePage /><AgentInteractionChrome />
      <WorldAgentConversation surface="plan" worldId={selected.worldId} worldName="Integration World" />
    </WorldAgentConversationProvider>
  </AskPluginSlotProvider></AgentInteractionProvider>;
}

function IntegrationPlayPublisher() {
  const context = useMemo(() => ({surfaceId: "play" as const, label: "Play", campaignId: null, documentId: null,
    sessionNumber: null, ambientSummary: "World Run", sourceEnvelope: null}), []);
  const run = useMemo(() => ({worldId, runId: "run-one", runRevision: 3,
    surfaceInstanceId: "play-instance", contentBasis: {edition_revision: 0, edition_revision_id: null,
      content_sha256: "a".repeat(64)}, beatId: "beat:crossing", sceneId: "scene:west-gate",
    beatTitle: "The Crossing", sceneTitle: "West Gate"}), []);
  usePublishAgentSurfaceContext(context);
  usePublishWorldPlayConversation(run, null);
  return null;
}

function SwitchableNativeIntegrationPage() {
  const [surface, setSurface] = useState<"plan" | "play">("plan");
  return <AgentInteractionProvider><AskPluginSlotProvider><WorldAgentConversationProvider worldId={worldId}>
    <button type="button" onClick={() => setSurface(current => current === "plan" ? "play" : "plan")}>Switch surface</button>
    {surface === "plan" ? <PlanSurfacePage /> : <SurfaceContextProvider><IntegrationPlayPublisher /></SurfaceContextProvider>}
    <AgentInteractionChrome /><WorldAgentConversation surface={surface} worldId={worldId} worldName="Integration World" />
  </WorldAgentConversationProvider></AskPluginSlotProvider></AgentInteractionProvider>;
}

function ThreadSwitchControl() {
  const agent = useAgentInteraction();
  return <button type="button" onClick={() => agent.createThread("Switched during Apply")}>Switch Agent thread</button>;
}

function setupWorldApi() {
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext());
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{
      schema_version: "dmb_world_container_record_v1",
      world_id: worldId,
      name: "Integration World",
      source_root_relpath: "corpus/integration-world",
      created_at: "2026-01-01T00:00:00Z",
    }],
  });
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockImplementation(async () => planRecord());
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockImplementation(async () => ({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [planRecord()],
  }));
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockImplementation(async () => ({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record: planRecord(),
    markdown: savedMarkdown,
    content_sha256: savedDigest,
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: savedRevision,
  }));
  vi.spyOn(liveApi, "getWorldPlanDocumentEditActions").mockResolvedValue({
    schema_version: "dmb_world_plan_action_projection_v1",
    basis: {
      world_id: worldId,
      document_id: documentId,
      object_revision: savedRevision,
      work_revision_id: "00000000-0000-4000-8000-000000000010",
      revision_n: 1,
      content_sha256: savedDigest,
    },
    actions: [],
  });
}

it("reopens and saves a native suggestion for the second identical selection", async () => {
  const source = "# Plan\n\nSame passage.\n\nOther prose.\n\nSame passage.\n";
  setupWorldApi();
  const current = setupPlanAuthoringIntegration(planRecord(), source, "Only second changed.");
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const tree = () => <StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>;
  let view = render(tree());
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    const positions: number[] = [];
    editor.state.doc.descendants((node, position) => { if (node.isText && node.text === "Same passage.") positions.push(position); });
    expect(positions).toHaveLength(2);
    act(() => editor.commands.setTextSelection({from: positions[1]!, to: positions[1]! + "Same passage.".length}));
    const before = editor.getJSON();
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = await screen.findByRole("region", {name: "World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target: {value: "Revise this passage."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · Change$/));
    fireEvent.click(within(conversation).getByRole("button", {name: "Request a Plan change"}));
    const send = within(conversation).getByRole("button", {name: "Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(current.post).toHaveBeenCalledTimes(1));
    const capture = current.post.mock.calls[0]![0].plan_authoring_capture!;
    expect(capture).toMatchObject({target_kind: "replace_selection", selected_text: "Same passage.",
      from: positions[1], to: positions[1]! + "Same passage.".length});
    await screen.findByRole("textbox", {name: "Suggestion text"});
    expect(editor.getJSON()).toEqual(before);
    expect(current.readSaved().markdown).toBe(source);
    view.unmount();
    window.getSelection()?.removeAllRanges();

    view = render(tree());
    const reopened = await screen.findByTestId("world-owned-plan-markdown-editor");
    const reopenedEditor = (reopened.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    expect(reopenedEditor.getJSON()).toEqual(before);
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    fireEvent.click(await screen.findByText("Trace", {exact: true}));
    await screen.findByRole("textbox", {name: "Suggestion text"});
    expect(current.post).toHaveBeenCalledTimes(1);
    expect(current.readSaved().markdown).toBe(source);
    const review = await screen.findByRole("region", {name: "Suggestion review"});
    fireEvent.click(within(review).getByRole("button", {name: "Save", exact: true}));
    await waitFor(() => expect(current.readReview()?.state).toBe("applied"));
    const saved = current.readSaved();
    expect(saved.record.revision).toBe(8);
    expect(saved.markdown.match(/Same passage\./g)).toHaveLength(1);
    expect(saved.markdown.indexOf("Same passage.")).toBeLessThan(saved.markdown.indexOf("Other prose."));
    expect(saved.markdown.indexOf("Only second changed.")).toBeGreaterThan(saved.markdown.indexOf("Other prose."));
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(1);
    expect(current.legacyProposal).not.toHaveBeenCalled();
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
    view.unmount();
    view = render(tree());
    const savedSurface = await screen.findByTestId("world-owned-plan-markdown-editor");
    await waitFor(() => expect(savedSurface).toHaveTextContent("Only second changed."));
    expect(savedSurface.textContent?.match(/Same passage\./g)).toHaveLength(1);
    expect(current.post).toHaveBeenCalledTimes(1);
  } finally {
    view.unmount();
    sessionStorage.clear();
  }
}, 30_000);

beforeAll(() => {
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: webcrypto });
});

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  window.history.replaceState({}, "", "/");
  capturedChrome.editorTools = null;
  savedMarkdown = initialMarkdown;
  savedRevision = 7;
  savedDigest = "b".repeat(64);
});

it("keeps a Scene target available when a sibling Option has multiple paragraphs", async () => {
  const markdown = [
    "# Plan",
    "",
    "<!-- dmb-playable-element:v2 kind=beat id=beat:smoke beat_kind=spine -->",
    "## Smoke",
    "",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:smoke -->",
    "### Quiet scene",
    "",
    "Scene body.",
    "",
    "<!-- dmb-playable-element:v2 kind=choice id=choice:smoke scene=scene:smoke -->",
    "### Choose",
    "",
    "<!-- dmb-playable-element:v2 kind=option id=option:smoke -->",
    "- **Continue the smoke test.**",
    "",
    "  First option paragraph.",
    "",
    "  Second option paragraph.",
    "",
  ].join("\n");
  const imported = markdownToTiptapDoc(markdown);
  const editor = new Editor({ extensions: DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, content: imported.doc });
  try {
    const before = editor.getJSON();
    const beforeList = before.content?.find((node) => node.type === "bulletList");
    expect(beforeList?.content?.[0]?.content).toHaveLength(3);
    const reloaded = markdownToTiptapDoc(tiptapJsonToSemanticMarkdown(before)).doc;
    const afterList = reloaded.content?.find((node) => node.type === "bulletList");
    expect(afterList?.content?.[0]?.content).toHaveLength(3);
    const target = await resolvePlayableBodyTarget(editor, { kind: "scene", id: "scene:smoke" });
    expect(target.targetBodyMarkdown).toBe("Scene body.\n");
    expect(playableBodyProtectedStructureMatches(before, reloaded, target)).toBe(true);
  } finally { editor.destroy(); }
});

it.each(liveApplyScenarios)("stages, reviews, explicitly saves, and reloads a live %s edit on the mounted editor", async (label, sourceMarkdown, replacementMarkdown, expectedAppliedText) => {
  setupWorldApi();
  const current = setupPlanAuthoringIntegration(planRecord(), sourceMarkdown, replacementMarkdown);
  const location = "/plan?world=" + worldId + "&documentId=" + documentId;
  window.history.replaceState({}, "", location);
  const tree = () => <StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>;
  let view = render(tree());
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const element = surface.querySelector(".ProseMirror") as HTMLElement & { editor: Editor };
    const editor = element.editor;
    const firstParagraph = editor.state.doc.firstChild!;
    expect(firstParagraph.type.name).toBe("paragraph");
    const originalParagraph = firstParagraph.textContent;
    const firstSentenceEnd = originalParagraph.indexOf(".") + 1;
    expect(firstSentenceEnd).toBeGreaterThan(0);
    const position = 1 + firstSentenceEnd;
    act(() => editor.commands.setTextSelection(position));
    const before = editor.getJSON();
    const beforeText = editor.state.doc.textBetween(0, editor.state.doc.content.size, "");
    const originalQuotes = before.content?.filter(node => node.type === "blockquote") ?? [];
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = await screen.findByRole("region", {name: "World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"}))
      .toHaveAttribute("aria-busy", "false"));
    const field = within(conversation).getByLabelText("Message DungeonBuddy");
    fireEvent.change(field, {target: {value: "Add a warm light source to the opening."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · Change$/));
    fireEvent.click(within(conversation).getByRole("button", {name: "Request a Plan change"}));
    const send = within(conversation).getByRole("button", {name: "Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(current.post).toHaveBeenCalledTimes(1));
    const request = current.post.mock.calls[0]![0];
    const capture = request.plan_authoring_capture!;
    expect(request.plan_requested_operation).toBe("write_current_page");
    expect(request.owner_scope).toEqual({kind: "world", world_id: worldId});
    expect(request.primary_work.object_id).toBe(documentId);
    expect(capture).toMatchObject({
      schema: "dmb_plan_authoring_capture_v1", world_id: worldId, document_id: documentId,
      base_revision: 7, target_kind: "insert_at_caret", selected_text: "", from: position, to: position,
    });
    expect(JSON.parse(capture.editor_json)).toEqual(before);
    expect(capture.draft_markdown).toContain(originalParagraph);
    expect(request).not.toHaveProperty("session");
    const suggestion = await screen.findByRole("textbox", {name: "Suggestion text"});
    expect(suggestion).toHaveTextContent(expectedAppliedText);
    expect(suggestion.closest("[data-turn-id]")).toBeNull();
    expect(editor.getJSON()).toEqual(before);
    expect(current.readSaved().markdown).toBe(sourceMarkdown);
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(0);
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
    expect(current.legacyProposal).not.toHaveBeenCalled();
    fireEvent.click(within(screen.getByRole("region", {name: "Suggestion review"})).getByRole("button", {name: "Save", exact: true}));
    await waitFor(() => expect(current.readReview()?.state).toBe("applied"));
    const saved = current.readSaved();
    expect(saved.record.revision).toBe(8);
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(1);
    const after = editor.getJSON();
    const afterText = editor.state.doc.textBetween(0, editor.state.doc.content.size, "");
    const insertedText = label === "canonical READ-ALOUD callout"
      ? replacementMarkdown.split("\n").slice(1).map(line => line.replace(/^> ?/, "")).join("\n")
      : replacementMarkdown;
    // The inserted block splits the paragraph; Markdown reload drops its one
    // leading boundary space, while every other original character is protected.
    const protectedSuffix = beforeText.slice(firstSentenceEnd).replace(/^ /, "");
    const expectedText = beforeText.slice(0, firstSentenceEnd) + insertedText + protectedSuffix;
    expect(afterText).toBe(expectedText);
    expect(saved.markdown).toBe(tiptapJsonToSemanticMarkdown(after));
    if (label === "canonical READ-ALOUD callout") expect(saved.markdown).toContain("> [!READ-ALOUD]");
    if (label === "plain root blockquote") {
      expect(after.content?.filter(node => node.type === "blockquote")).toEqual(originalQuotes);
      expect(saved.markdown).toContain("> A root-level witness keeps watch from the broken wall.");
    }
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
    view.unmount();
    window.history.replaceState({}, "", location);
    view = render(tree());
    const reopened = await screen.findByTestId("world-owned-plan-markdown-editor");
    await waitFor(() => {
      const reopenedEditor = (reopened.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
      expect(reopenedEditor.getJSON()).toEqual(after);
    });
    expect(liveApi.getWorldOwnedPlanSnapshot).toHaveBeenLastCalledWith(documentId, expect.any(AbortSignal));
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    await screen.findByRole("region", {name: "World conversation"});
    fireEvent.click(await screen.findByText("Trace", {selector: "summary"}));
    await screen.findByText("Suggestion saved on the Plan.");
    expect(screen.queryByRole("textbox", {name: "Suggestion text"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Save", exact: true})).not.toBeInTheDocument();
    expect(current.readReview()?.state).toBe("applied");
    expect(current.post).toHaveBeenCalledTimes(1);
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(1);
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
  } finally {
    view.unmount();
    sessionStorage.clear();
  }
});

const session29SectionCases = [
  {
    label: "parent Beat",
    heading: "The Hours They Bought",
    includedChild: "Mireward After the Attack",
    excludedPeer: "Sixteen People Still Sleeping",
  },
  {
    label: "scene",
    heading: "Mireward After the Attack",
    includedChild: "The town is damaged but functioning.",
    excludedPeer: "What Do You Do With the Time You Bought?",
  },
] as const;

async function currentSectionRoundTrip(
  sourceMarkdown: string, heading: string, replacementForDraft: (draft: string) => string,
  verifyCapture: (selectedText: string, draft: string) => void,
  verifySaved: (markdown: string) => void,
) {
  setupWorldApi();
  const current = setupPlanAuthoringIntegration(planRecord(), sourceMarkdown, replacementForDraft);
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const tree = () => <StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>;
  let view = render(tree());
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    const before = editor.getJSON();
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = await screen.findByRole("region", {name: "World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target: {value: `Revise ${heading} with reviewed details.`}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · Change$/));
    fireEvent.click(within(conversation).getByRole("button", {name: "Request a Plan change"}));
    const targetSummary = within(conversation).getByText("Choose section").closest("summary")!;
    expect(targetSummary.closest("details")).not.toHaveAttribute("open");
    fireEvent.click(targetSummary);
    expect(targetSummary.closest("details")).toHaveAttribute("open");
    fireEvent.click(within(conversation).getByRole("button", {name: "Refresh sections"}));
    const select = within(conversation).getByRole("combobox", {name: "Plan section (optional)"}) as HTMLSelectElement;
    expect(select).toHaveAttribute("aria-describedby", "world-plan-agent-target-help");
    await waitFor(() => expect(Array.from(select.options).some(option => option.textContent?.includes(heading))).toBe(true));
    const option = Array.from(select.options).find(row => row.textContent?.includes(heading))!;
    expect(option.disabled).toBe(false);
    fireEvent.change(select, {target: {value: option.value}});
    await waitFor(() => expect(editor.state.selection.empty).toBe(false));
    const {from, to} = editor.state.selection;
    expect(editor.getJSON()).toEqual(before);
    expect(current.post).not.toHaveBeenCalled();
    expect(current.commands).not.toHaveBeenCalled();
    const send = within(conversation).getByRole("button", {name: "Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(current.post).toHaveBeenCalledTimes(1));
    const capture = current.post.mock.calls[0]![0].plan_authoring_capture!;
    expect(current.post.mock.calls[0]![0].plan_requested_operation).toBe("write_current_page");
    expect(capture).toMatchObject({world_id: worldId, document_id: documentId, base_revision: 7,
      target_kind: "replace_selection", from, to});
    expect(JSON.parse(capture.editor_json)).toEqual(before);
    verifyCapture(capture.selected_text, capture.draft_markdown);
    const replacement = replacementForDraft(capture.draft_markdown);
    const canonicalReplacement = tiptapJsonToSemanticMarkdown(markdownToTiptapDoc(replacement).doc);
    const expected = selectedMarkdownSection(capture.draft_markdown, heading).replace(canonicalReplacement);
    await screen.findByRole("textbox", {name: "Suggestion text"});
    expect(editor.getJSON()).toEqual(before);
    expect(current.readSaved().markdown).toBe(sourceMarkdown);
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(0);
    expect(current.legacyProposal).not.toHaveBeenCalled();
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
    fireEvent.click(within(screen.getByRole("region", {name: "Suggestion review"})).getByRole("button", {name: "Save", exact: true}));
    await waitFor(() => expect(current.readReview()?.state).toBe("applied"));
    const saved = current.readSaved();
    expect(saved.record.revision).toBe(8);
    expect(normalizeThematicBreakSpacing(saved.markdown)).toBe(normalizeThematicBreakSpacing(expected));
    verifySaved(saved.markdown);
    const after = editor.getJSON();
    expect(tiptapJsonToSemanticMarkdown(after)).toBe(saved.markdown);
    view.unmount();
    window.history.replaceState({}, "", location);
    view = render(tree());
    const reopened = await screen.findByTestId("world-owned-plan-markdown-editor");
    await waitFor(() => expect((reopened.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor.getJSON()).toEqual(after));
    verifySaved(current.readSaved().markdown);
    expect(current.post).toHaveBeenCalledTimes(1);
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(1);
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
  } finally {
    view.unmount();
    sessionStorage.clear();
  }
}

it.each(["nested", "switch", "draft switch", "Session 29"])("limits section proposals to the focused Scene after clearing Ask focus (%s)", async fixture => {
  setupWorldApi();
  const initial = fixture === "Session 29" ? session29Markdown : protectedScenePlanMarkdown.replace("A clearly synthetic", "#### Inside the scene\n\nA clearly synthetic");
  const switching = fixture.endsWith("switch");
  if (fixture === "draft switch") {
    // Only the first Scene exists in the saved projection, so navigating cannot set Ask focus.
    const saved = projection.buildWorldPlanCardProjectionModel({document: markdownToTiptapDoc(initial).doc, markdown: initial});
    vi.spyOn(projection, "buildWorldPlanCardProjectionModel").mockReturnValue(saved);
  }
  const source = switching ? initial + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:second -->\n### Second scene\n\nSecond scene body.\n" : initial;
  const current = setupPlanAuthoringIntegration(planRecord(), source, "No change");
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const view = render(<SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider>);
  try {
    await screen.findByRole("region", {name: "Focused Plan scene"});
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = within(await screen.findByRole("region", {name: "World conversation"}));
    await waitFor(() => expect(conversation.getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    fireEvent.change(conversation.getByLabelText("Message DungeonBuddy"), {target: {value: "Revise this section."}});
    fireEvent.click(conversation.getByText(/^(Automatic|Plan change) · Change$/));
    fireEvent.click(conversation.getByRole("button", {name: "Request a Plan change"}));
    fireEvent.click(screen.getByTitle("Conversation options"));
    fireEvent.click(screen.getByRole("button", {name: "Show context"}));
    fireEvent.click(screen.getByRole("button", {name: "Clear Ask target"}));
    fireEvent.click(conversation.getByText("Choose section"));
    fireEvent.click(conversation.getByRole("button", {name: "Refresh sections"}));
    const select = conversation.getByRole("combobox", {name: "Plan section (optional)"});
    await conversation.findByText(/inside this scene|no heading sections/i);
    if (switching) {
      await within(select).findByRole("option", {name: /Inside the scene/});
      fireEvent.click(await screen.findByRole("button", {name:"Show scene: Second scene"}));
      if (fixture === "switch") {
        expect(select).not.toBeInTheDocument();
        expect(conversation.getByLabelText("Actual Plan change target")).toHaveTextContent("Replace scene body: Second scene");
        fireEvent.click(screen.getByRole("button", {name: "Clear Ask target"}));
        fireEvent.click(conversation.getByText("Choose section"));
      } else {
        expect(screen.queryByRole("button", {name: "Clear Ask target"})).toBeNull();
      }
      const reopened = conversation.getByRole("combobox", {name: "Plan section (optional)"});
      expect(reopened).not.toHaveTextContent("Inside the scene");
      fireEvent.click(conversation.getByRole("button", {name: "Refresh sections"}));
      await conversation.findByText(/no heading sections/i);
      expect(reopened).not.toHaveTextContent("Inside the scene");
    } else if (fixture === "nested") {
      const inside = await within(select).findByRole("option", {name: /Inside the scene/});
      expect(inside).toBeEnabled();
      fireEvent.change(select, {target: {value: (inside as HTMLOptionElement).value}});
      await waitFor(() => expect(conversation.getByLabelText("Actual Plan change target")).toHaveTextContent("Replace selected editor text"));
    } else {
      for (const {heading} of session29SectionCases) expect(select).not.toHaveTextContent(heading);
    }
    expect(select).not.toHaveTextContent(/Smoke test|Quiet test scene/);
    expect(current.post).not.toHaveBeenCalled();
    expect(current.readSaved().markdown).toBe(source);
  } finally {
    view.unmount();
    sessionStorage.clear();
  }
});

it.each(session29SectionCases)("saves a reviewed Session 29 $label subtree in the unscoped editor", async (sectionCase) => {
  // Exercise whole-document authoring separately from the focused Scene editor.
  const project = projection.projectWorldPlanDocument;
  vi.spyOn(projection, "projectWorldPlanDocument").mockImplementation(input => ({
    ...project(input), model: {status: "empty" as const},
  }));
  expect(session29V2Markers(session29Markdown)).toHaveLength(90);
  expect(session29NodeLinks(session29Markdown)).toHaveLength(72);
  await currentSectionRoundTrip(session29Markdown, sectionCase.heading,
    draft => reviseFirstSectionProse(selectedMarkdownSection(draft, sectionCase.heading).fragment),
    (selected, draft) => {
      expect(selected).toContain(sectionCase.heading);
      expect(selected).toContain(sectionCase.includedChild);
      expect(selected).not.toContain(sectionCase.excludedPeer);
      expect(session29V2Markers(draft)).toEqual(session29V2Markers(session29Markdown));
      expect(session29NodeLinks(draft)).toEqual(session29NodeLinks(session29Markdown));
    },
    markdown => {
      expect(session29V2Markers(markdown)).toEqual(session29V2Markers(session29Markdown));
      expect(session29NodeLinks(markdown)).toEqual(session29NodeLinks(session29Markdown));
      expect(markdown).toContain("reviewed section detail");
    });
}, 30_000);

it("stages, explicitly saves, and reloads rich content inside one selected World Plan section", async () => {
  const sourceMarkdown = [
    "# Plan",
    "",
    "## Mireward",
    "",
    "### After the attack",
    "",
    "The town waits.",
    "",
    "## North Road",
    "",
    "A different route.",
  ].join("\n");
  const replacementMarkdown = [
    "## Mireward",
    "",
    "### After the attack",
    "",
    "The **watcher** waits for *a signal*.",
    "",
    "> The first witness speaks from the gate.",
    ">",
    "> The second witness answers from the river.",
    "",
    "> [!READ-ALOUD]",
    "> The river carries a low, silver sound.",
    "",
    "> [!DECISION-CONSEQUENCE]",
    "> ### Decision",
    "> Hold the bridge.",
    ">",
    "> ### Consequence",
    "> The town keeps the crossing until dawn.",
  ].join("\n");
  const canonicalReplacement = tiptapJsonToSemanticMarkdown(markdownToTiptapDoc(replacementMarkdown).doc);
  await currentSectionRoundTrip(sourceMarkdown, "Mireward", () => replacementMarkdown,
    selected => {
      expect(selected).toContain("Mireward");
      expect(selected).toContain("After the attack");
      expect(selected).toContain("The town waits.");
      expect(selected).not.toContain("North Road");
      expect(selected).not.toContain("A different route.");
    },
    markdown => {
      expect(selectedMarkdownSection(markdown, "Mireward").fragment).toBe(canonicalReplacement);
      expect(selectedMarkdownSection(markdown, "North Road").fragment).toBe(selectedMarkdownSection(tiptapJsonToSemanticMarkdown(markdownToTiptapDoc(sourceMarkdown).doc), "North Road").fragment);
      const semanticTree = JSON.stringify(markdownToTiptapDoc(selectedMarkdownSection(markdown, "Mireward").fragment).doc);
      for (const type of ["bold", "italic", "blockquote", "callout", "decisionConsequence"]) {
        expect(semanticTree).toContain(`"type":"${type}"`);
      }
    });
}, 30_000);

it("settles a late native Plan turn after unmount and recovers its suggestion without applying or reposting", async () => {
  setupWorldApi();
  const current = setupPlanAuthoringIntegration(planRecord(), initialMarkdown, "A late lantern glows.");
  const respond = current.post.getMockImplementation()!;
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  current.post.mockImplementation(async request => { await gate; return respond(request); });
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const tree = () => <StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>;
  const pendingPrefix = `dmb:world-plan-pending-ask:v1:${encodeURIComponent(worldId)}:${encodeURIComponent(documentId)}:`;
  const pendingKeys = () => Object.keys(localStorage).filter(key => key.startsWith(pendingPrefix));
  const namespace = `world-plan-agent:world:${encodeURIComponent(worldId)}:document:${encodeURIComponent(documentId)}`;
  let view = render(tree());
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    const before = editor.getJSON();
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = await screen.findByRole("region", {name: "World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target: {value: "Add a late lantern."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · Change$/));
    fireEvent.click(within(conversation).getByRole("button", {name: "Request a Plan change"}));
    const send = within(conversation).getByRole("button", {name: "Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(current.post).toHaveBeenCalledTimes(1));
    expect(pendingKeys()).toHaveLength(1);
    const request = current.post.mock.calls[0]![0];
    expect(JSON.parse(localStorage.getItem(pendingKeys()[0]!)!)).toMatchObject({
      schema: "dmb_world_plan_pending_ask_v1", request,
      origin: {worldId, documentId, objectRevision: 7},
    });
    expect(request.plan_requested_operation).toBe("write_current_page");
    expect(request.plan_authoring_capture).toMatchObject({world_id: worldId, document_id: documentId, base_revision: 7});
    view.unmount();
    await act(async () => { release(); await current.post.mock.results[0]!.value; });
    await waitFor(() => expect(pendingKeys()).toHaveLength(0));
    expect(editor.getJSON()).toEqual(before);
    expect(current.commands).not.toHaveBeenCalled();
    expect(current.readReview()).toBeNull();
    expect(current.readSaved().markdown).toBe(initialMarkdown);
    expect(current.readSaved().record.revision).toBe(7);
    expect(localStorage.getItem(activeThreadStorageKey(namespace, "plan", documentId))).toBeNull();
    expect(localStorage.getItem(threadIndexStorageKey(namespace, "plan", documentId))).toBeNull();

    // The accepted turn belongs to durable World history. A fresh mount must
    // recover it without reposting or silently applying its proposed edit.
    view = render(tree());
    const reopenedSurface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const reopenedEditor = (reopenedSurface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    fireEvent.click(await screen.findByText("Trace", {exact: true}));
    expect(await screen.findByRole("textbox", {name: "Suggestion text"})).toHaveTextContent("A late lantern glows.");
    expect(await screen.findByText("Add a late lantern.", {exact: true})).toBeInTheDocument();
    expect(reopenedEditor.getJSON()).toEqual(before);
    expect(reopenedEditor.state.doc.textBetween(0, reopenedEditor.state.doc.content.size, "")).not.toContain("A late lantern glows.");
    expect(current.readSaved().markdown).toBe(initialMarkdown);
    expect(current.readSaved().record.revision).toBe(7);
    expect(current.commands).toHaveBeenCalled();
    expect(current.commands.mock.calls.map(call => call[2].operation)).toEqual(["open"]);
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
    expect(current.legacyProposal).not.toHaveBeenCalled();
    expect(current.post).toHaveBeenCalledTimes(1);
  } finally {
    release();
    view.unmount();
    sessionStorage.clear();
  }
});

it.each([
  ["indeterminate", () => Object.assign(new Error("The Plan action outcome is indeterminate."), {status: 409})],
  ["network uncertainty", () => new TypeError("Network response was lost.")],
] as const)("keeps %s Plan authoring out of review and preserves exact recovery identity", async (_label, failure) => {
  setupWorldApi();
  const current = setupPlanAuthoringIntegration(planRecord(), initialMarkdown, "A distant bell sounds.");
  current.post.mockRejectedValueOnce(failure());
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const tree = () => <StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>;
  let view = render(tree());
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    const before = editor.getJSON();
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = await screen.findByRole("region", {name: "World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target: {value: "Add a distant bell."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · Change$/));
    fireEvent.click(within(conversation).getByRole("button", {name: "Request a Plan change"}));
    const send = within(conversation).getByRole("button", {name: "Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(current.post).toHaveBeenCalledTimes(1));
    const request = current.post.mock.calls[0]![0];
    await act(async () => { await current.post.mock.results[0]!.value.catch(() => undefined); });
    await screen.findByText("1 saved Ask outcome needs a history check. Nothing will be resent.");
    await waitFor(() => expect(localStorage.getItem(
      Object.keys(localStorage).find(key => key.startsWith(`dmb:world-plan-pending-ask:v1:${encodeURIComponent(worldId)}:${encodeURIComponent(documentId)}:`)) ?? ""
    )).not.toBeNull());
    const prefix = `dmb:world-plan-pending-ask:v1:${encodeURIComponent(worldId)}:${encodeURIComponent(documentId)}:`;
    const keys = Object.keys(localStorage).filter(key => key.startsWith(prefix));
    expect(keys).toHaveLength(1);
    const retained = localStorage.getItem(keys[0]!)!;
    expect(JSON.parse(retained)).toMatchObject({request, origin: {worldId, documentId, objectRevision: 7}});
    expect(request.plan_authoring_capture?.idempotency_key).toBeTruthy();
    expect(screen.queryByRole("region", {name: "Suggestion review"})).not.toBeInTheDocument();
    expect(current.readReview()).toBeNull();
    expect(editor.getJSON()).toEqual(before);
    expect(current.readSaved().markdown).toBe(initialMarkdown);
    expect(current.commands).not.toHaveBeenCalled();
    expect(current.legacyProposal).not.toHaveBeenCalled();
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
    view.unmount();
    view = render(tree());
    const reopened = await screen.findByTestId("world-owned-plan-markdown-editor");
    const reopenedEditor = (reopened.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    expect(reopenedEditor.getJSON()).toEqual(before);
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    await waitFor(() => expect(screen.getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    fireEvent.click(screen.getByTitle("Conversation options"));
    const refresh = await screen.findByRole("button", {name: "Refresh World history"});
    await waitFor(() => expect(refresh).toBeEnabled());
    const callsBeforeRefresh = vi.mocked(conversationLibrary.readActiveConversationMessages).mock.calls.length;
    fireEvent.click(refresh);
    await waitFor(() => expect(conversationLibrary.readActiveConversationMessages).toHaveBeenCalledTimes(callsBeforeRefresh + 1));
    expect(current.post).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem(keys[0]!)).toBe(retained);
    expect(current.readReview()).toBeNull();
    expect(current.readSaved().markdown).toBe(initialMarkdown);
    expect(current.commands).not.toHaveBeenCalled();
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
  } finally {
    view.unmount();
    sessionStorage.clear();
  }
});

it("rejects an initial native proposal whose origin key differs from its sealed capture", async () => {
  setupWorldApi();
  const foreignKey = "00000000-0000-4000-8000-000000000033";
  const current = setupPlanAuthoringIntegration(planRecord(), initialMarkdown, "FOREIGN-ACTION-REPLACEMENT");
  const respond = current.post.getMockImplementation()!;
  let returnedOrigin = "";
  current.post.mockImplementation(async request => {
    const response = await respond(request);
    if (!("plan_proposal" in response) || !response.plan_proposal) throw new Error("Expected the sealed proposal fixture.");
    // The retained history and returned response share this proposal. Keep both
    // corrupt: a valid saved proposal must not launder an uncorrelated reply.
    response.plan_proposal.origin.idempotency_key = foreignKey;
    returnedOrigin = response.plan_proposal.origin.idempotency_key;
    return response;
  });
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const view = render(<StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>);
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    const before = editor.getJSON();
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = await screen.findByRole("region", {name: "World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target: {value: "Add a distant bell."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · Change$/));
    fireEvent.click(within(conversation).getByRole("button", {name: "Request a Plan change"}));
    const send = within(conversation).getByRole("button", {name: "Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(current.post).toHaveBeenCalledTimes(1));
    await screen.findByText("Reply details contained an invalid Graph-context receipt. The saved message and page suggestion were kept.");
    expect(returnedOrigin).toBe(foreignKey);
    const request = current.post.mock.calls[0]![0];
    expect(request.plan_requested_operation).toBe("write_current_page");
    expect(request.plan_authoring_capture!.idempotency_key).not.toBe(foreignKey);
    expect(request.plan_authoring_capture).toMatchObject({world_id: worldId, document_id: documentId, base_revision: 7});
    expect(screen.queryByRole("textbox", {name: "Suggestion text"})).not.toBeInTheDocument();
    expect(screen.queryByRole("region", {name: "Suggestion review"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Save", exact: true})).not.toBeInTheDocument();
    expect(editor.getJSON()).toEqual(before);
    expect(surface).not.toHaveTextContent("FOREIGN-ACTION-REPLACEMENT");
    expect(current.readSaved().markdown).toBe(initialMarkdown);
    expect(current.readSaved().record.revision).toBe(7);
    expect(current.readReview()).toBeNull();
    expect(current.commands).not.toHaveBeenCalled();
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
    expect(current.legacyProposal).not.toHaveBeenCalled();
    expect(current.post).toHaveBeenCalledTimes(1);
  } finally {
    view.unmount();
    sessionStorage.clear();
  }
});

it("rejects a conversation switch during deferred native Save without changing the mounted editor", async () => {
  setupWorldApi();
  const current = setupPlanAuthoringIntegration(planRecord(), initialMarkdown, "A lantern glows under the arch.");
  const nextConversation = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
  let switched = false;
  let freshPointerReads = 0;
  const messages = vi.mocked(conversationLibrary.readActiveConversationMessages);
  const readMessages = messages.getMockImplementation()!;
  messages.mockImplementation(async (...args) => {
    const page = await readMessages(...args);
    if (!switched) return page;
    freshPointerReads += 1;
    return {...page, conversation_id: nextConversation, active_conversation_id: nextConversation,
      pointer_revision: 5, messages: [], next_before_sequence: null};
  });
  const history = vi.mocked(liveApi.getWorldAgentConversationHistory);
  const readHistory = history.getMockImplementation()!;
  history.mockImplementation(async (...args) => {
    const page = await readHistory(...args);
    return switched ? {...page, conversation_id: nextConversation, active_conversation_id: nextConversation,
      pointer_revision: 5, turns: [], next_before_sequence: null} : page;
  });
  const actions = vi.mocked(liveApi.getWorldPlanConversationActions);
  const readActions = actions.getMockImplementation()!;
  actions.mockImplementation(async (...args) => {
    expect(args[0]).toBe(worldId);
    if (args[1] !== nextConversation) return readActions(...args);
    expect(switched).toBe(true);
    return {schema_version: "dmb_world_plan_action_conversation_projection_v1", world_id: worldId,
      conversation_id: nextConversation, actions: [], next_before_action_sequence: null};
  });
  const reset = vi.spyOn(liveApi, "postWorldAgentNewConversation").mockImplementation(async (world, command) => {
    expect(world).toBe(worldId);
    expect(command).toMatchObject({expected_pointer_revision: 4,
      expected_active_conversation_id: "11111111-1111-4111-8111-111111111111"});
    switched = true;
    return {schema: "dmb_agent_new_conversation_response_v1", world_id: worldId,
      conversation_id: nextConversation, active_conversation_id: nextConversation, pointer_revision: 5};
  });
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const view = render(<StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>);
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    const before = editor.getJSON();
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = await screen.findByRole("region", {name: "World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target: {value: "Add a lantern."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · Change$/));
    fireEvent.click(within(conversation).getByRole("button", {name: "Request a Plan change"}));
    const send = within(conversation).getByRole("button", {name: "Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await screen.findByRole("textbox", {name: "Suggestion text"});
    const save = within(screen.getByRole("region", {name: "Suggestion review"})).getByRole("button", {name: "Save", exact: true});
    await waitFor(() => expect(save).toBeEnabled());
    const realRestore = planEdit.restorePlanAuthoringTarget;
    const restore = vi.spyOn(planEdit, "restorePlanAuthoringTarget").mockImplementationOnce(async (...args) => {
      await gate;
      return realRestore(...args);
    });
    fireEvent.click(save);
    await waitFor(() => expect(restore).toHaveBeenCalledTimes(1));
    const pendingRestore = restore.mock.results[0]!.value;
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    expect(screen.getByRole("region", {name: "World conversation"})).toBeVisible();
    const newConversation = screen.getByRole("button", {name: "New conversation", exact: true});
    await waitFor(() => expect(newConversation).toBeEnabled());
    fireEvent.click(newConversation);
    await waitFor(() => expect(reset).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(freshPointerReads).toBeGreaterThan(0));
    await waitFor(() => expect(screen.queryByRole("region", {name: "Suggestion review"})).not.toBeInTheDocument());
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    await act(async () => {
      release();
      await pendingRestore.catch((error: unknown) => expect(error).toBeInstanceOf(planEdit.PlanEditGuardError));
    });
    expect(editor.getJSON()).toEqual(before);
    expect(editor.state.doc.textBetween(0, editor.state.doc.content.size, "")).not.toContain("A lantern glows under the arch.");
    expect(screen.queryByRole("region", {name: "Suggestion review"})).not.toBeInTheDocument();
    expect(current.readSaved().markdown).toBe(initialMarkdown);
    expect(current.readSaved().record.revision).toBe(7);
    expect(current.commands.mock.calls.map(call => call[2].operation)).toEqual(["open"]);
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
    expect(current.legacyProposal).not.toHaveBeenCalled();
    expect(current.post).toHaveBeenCalledTimes(1);
  } finally {
    release();
    view.unmount();
    sessionStorage.clear();
  }
});

async function currentSceneBodyRoundTrip(
  source: string, sceneId: string, replacement: string, originalBody: string,
  verifySaved: (markdown: string) => void, changeViewDuringSave: false | "round-trip" | "scene" = false,
) {
  setupWorldApi();
  const current = setupPlanAuthoringIntegration(planRecord(), source, replacement);
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const tree = () => <StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>;
  let view = render(tree());
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    const before = editor.getJSON();
    const target = await act(async () => resolvePlayableBodyTarget(editor, {kind: "scene", id: sceneId}));
    expect(target.targetBodyMarkdown).toBe(originalBody);
    const reader = await screen.findByRole("region", {name: "Focused Plan scene"});
    expect(within(reader).queryByRole("button", {name: "Select for Edit"})).not.toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = await screen.findByRole("region", {name: "World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    expect(within(conversation).getByLabelText("Actual Plan change target")).toHaveTextContent(`Replace scene body:`);
    expect(within(conversation).getByLabelText("Actual Plan change target")).toHaveTextContent(sceneId);
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target: {value: "Add one short GM cue to the current scene while preserving its original text."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · (Change|Question)$/));
    fireEvent.click(within(conversation).getByRole("button", {name: "Request a Plan change"}));
    const send = within(conversation).getByRole("button", {name: "Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(current.post).toHaveBeenCalledTimes(1));
    const request = current.post.mock.calls[0]![0];
    expect(request.plan_requested_operation).toBe("write_current_page");
    expect(request.playable_target).toMatchObject({kind: "scene", id: sceneId});
    expect(request.plan_authoring_capture).toMatchObject({world_id: worldId, document_id: documentId,
      base_revision: 7, target_kind: "replace_playable_body", selected_text: "",
      playable_target: {kind: "scene", id: sceneId, marker_grammar_version: "v2", body_markdown: originalBody}});
    expect(JSON.parse(request.plan_authoring_capture!.editor_json)).toEqual(before);
    await screen.findByRole("textbox", {name: "Suggestion text"});
    expect(editor.getJSON()).toEqual(before);
    expect(current.readSaved().markdown).toBe(source);
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(0);
    expect(current.legacyProposal).not.toHaveBeenCalled();
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
    if (changeViewDuringSave) {
      const dispatch = current.commands.getMockImplementation()!;
      current.commands.mockImplementation(async (...args) => {
        const review = await dispatch(...args);
        if (args[2].operation === "prepare") {
          fireEvent.click(screen.getByRole("button", { name: "Show scene: Second scene" }));
          if (changeViewDuringSave === "round-trip") fireEvent.click(screen.getByRole("button", { name: "Previous scene" }));
        }
        return review;
      });
    }
    fireEvent.click(within(screen.getByRole("region", {name: "Suggestion review"})).getByRole("button", {name: "Save", exact: true}));
    if (changeViewDuringSave) {
      await waitFor(() => expect(screen.queryAllByRole("alert").map(element => element.textContent).join(" | ")).toMatch(/differs from its sealed copy|changed/));
      expect(current.commands.mock.calls.some(call => call[2].operation === "prepare")).toBe(true);
      expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(0);
      expect(current.readReview()?.state).toBe("applying");
      expect(editor.getJSON()).toEqual(before);
      expect(current.readSaved().markdown).toBe(source);
      expect(current.ordinaryPrepare).not.toHaveBeenCalled();
      expect(current.ordinaryCommit).not.toHaveBeenCalled();
      expect(current.post).toHaveBeenCalledTimes(1);
      return;
    }
    await waitFor(() => expect(current.readReview()?.state, JSON.stringify({alerts: screen.queryAllByRole("alert").map(element => element.textContent), confirmCount: current.commands.mock.calls.filter(call => call[2].operation === "confirm").length, persistedUnchanged: current.readSaved().markdown === source})).toBe("applied"));
    const saved = current.readSaved();
    expect(saved.record.revision).toBe(8);
    const parsed = markdownToTiptapDoc(saved.markdown);
    expect(parsed.diagnostics.filter(diagnostic => diagnostic.level === "warning")).toEqual([]);
    expect(source.indexOf(originalBody)).toBe(source.lastIndexOf(originalBody));
    const canonicalReplacement = tiptapJsonToSemanticMarkdown(markdownToTiptapDoc(replacement).doc);
    // Only the selected body changes. Preserve the exact final Option delimiter.
    expect(source.endsWith("\n") && !source.endsWith("\n\n")).toBe(true);
    expect(saved.markdown).toBe(source.replace(originalBody, canonicalReplacement));
    expect(playableBodyProtectedStructureMatches(before, parsed.doc, target)).toBe(true);
    expect(session29V2Markers(saved.markdown)).toEqual(session29V2Markers(source));
    expect(session29NodeLinks(saved.markdown)).toEqual(session29NodeLinks(source));
    verifySaved(saved.markdown);
    const after = editor.getJSON();
    expect(tiptapJsonToSemanticMarkdown(after)).toBe(tiptapJsonToSemanticMarkdown(parsed.doc));
    const savedTarget = await act(async () => resolvePlayableBodyTarget(editor, {kind: "scene", id: sceneId}));
    expect(savedTarget.targetBodyMarkdown).toBe(tiptapJsonToSemanticMarkdown(markdownToTiptapDoc(replacement).doc));
    view.unmount();
    window.history.replaceState({}, "", location);
    view = render(tree());
    const reopened = await screen.findByTestId("world-owned-plan-markdown-editor");
    await waitFor(() => expect((reopened.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor.getJSON()).toEqual(after));
    expect(current.post).toHaveBeenCalledTimes(1);
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(1);
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
  } finally {
    view.unmount();
    sessionStorage.clear();
  }
}

it("saves a reviewed focused Scene body without changing surrounding Plan content", async () => {
  await currentSceneBodyRoundTrip(protectedScenePlanMarkdown, "scene:dogfood-smoke",
    "A clearly synthetic scene used only to verify the local Plan-to-Play path. No campaign canon.\n\nGM note: Pause here and invite the players to choose their next action.",
    "A clearly synthetic scene used only to verify the local Plan-to-Play path. No campaign canon.\n",
    markdown => {
      expect(markdown).toContain("DOGFOOD REVISION CHECK — saved for source pin verification.");
      expect(markdown).toContain("The air carries a cool, earthy scent of damp stone, like a cellar after rain.");
      expect(markdown).toContain("- Continue the smoke test.");
    });
});

it("saves a reviewed focused Scene edit with a protected multi-paragraph sibling Option", async () => {
  await currentSceneBodyRoundTrip(multiParagraphProtectedScenePlanMarkdown, "scene:smoke",
    "Scene body.\n\nGM note: Pause here for the players to choose their next action.", "Scene body.\n",
    markdown => {
      const doc = markdownToTiptapDoc(markdown).doc;
      const list = doc.content?.find(node => node.type === "bulletList");
      expect(list?.content?.[0]?.content).toHaveLength(3);
      expect(markdown).toContain("First option paragraph with [the guide](dmb-node:node:guide).");
      expect(markdown).toContain("Second option paragraph.");
    });
});

it("refuses switching cards away and back during Scene Save preparation", async () => {
  const source = protectedScenePlanMarkdown + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:second -->\n### Second scene\n\nSecond scene body.\n";
  await currentSceneBodyRoundTrip(source, "scene:dogfood-smoke",
    "A clearly synthetic scene used only to verify the local Plan-to-Play path. No campaign canon.\n\nOne reviewed cue.",
    "A clearly synthetic scene used only to verify the local Plan-to-Play path. No campaign canon.\n",
    () => {}, "round-trip");
});

it("refuses changing Scenes during Scene Save preparation", async () => {
  const source = protectedScenePlanMarkdown + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:second -->\n### Second scene\n\nSecond scene body.\n";
  await currentSceneBodyRoundTrip(source, "scene:dogfood-smoke",
    "A clearly synthetic scene used only to verify the local Plan-to-Play path. No campaign canon.\n\nOne reviewed cue.",
    "A clearly synthetic scene used only to verify the local Plan-to-Play path. No campaign canon.\n",
    () => {}, "scene");
});

it("does not apply a delayed Scene suggestion after navigating to another Scene", async () => {
  const source = protectedScenePlanMarkdown + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:second -->\n### Second scene\n\nSecond scene body.\n";
  setupWorldApi();
  const current = setupPlanAuthoringIntegration(planRecord(), source, "A reviewed replacement.");
  const respond = current.post.getMockImplementation()!;
  let release!: () => void;
  const gate = new Promise<void>(resolve => {release = resolve;});
  current.post.mockImplementation(async request => {await gate; return respond(request);});
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const view = render(<StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>);
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
    const before = editor.getJSON();
    fireEvent.click(await screen.findByRole("button", {name:"Show scene: Quiet test scene"}));
    fireEvent.click(await screen.findByRole("button", {name:"Open", exact:true}));
    const conversation = await screen.findByRole("region", {name:"World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name:"World conversation transcript"})).toHaveAttribute("aria-busy","false"));
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target:{value:"Add a cue to this Scene."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · (Change|Question)$/));
    fireEvent.click(within(conversation).getByRole("button", {name:"Request a Plan change"}));
    const send = within(conversation).getByRole("button", {name:"Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(current.post).toHaveBeenCalledTimes(1));
    expect(current.post.mock.calls[0]![0].playable_target).toMatchObject({kind:"scene",id:"scene:dogfood-smoke"});
    fireEvent.click(screen.getByRole("button", {name:"Show scene: Second scene"}));
    await waitFor(() => expect(within(conversation).getByLabelText("Actual Plan change target")).toHaveTextContent("scene:second"));
    await act(async () => {release(); await current.post.mock.results[0]!.value;});
    expect(screen.queryByRole("region", {name:"Suggestion review"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name:"Save", exact:true})).not.toBeInTheDocument();
    expect(current.readReview()).toBeNull();
    expect(editor.getJSON()).toEqual(before);
    expect(current.readSaved().markdown).toBe(source);
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(0);
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
  } finally {release(); view.unmount(); sessionStorage.clear();}
});

it("does not submit a newer Scene request while the first capture is pending", async () => {
  const source = protectedScenePlanMarkdown + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:second -->\n### Second scene\n\nSecond scene body.\n";
  setupWorldApi();
  const current = setupPlanAuthoringIntegration(planRecord(), source, "A reviewed replacement.");
  const respond = current.post.getMockImplementation()!;
  let release!: () => void;
  const gate = new Promise<void>(resolve => {release = resolve;});
  current.post.mockImplementation(async request => {await gate; return respond(request);});
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const view = render(<StrictMode><SelectedWorldProvider locationSnapshot={location}><CurrentIntegrationPage /></SelectedWorldProvider></StrictMode>);
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
    const before = editor.getJSON();
    fireEvent.click(await screen.findByRole("button", {name:"Show scene: Quiet test scene"}));
    fireEvent.click(await screen.findByRole("button", {name:"Open", exact:true}));
    const conversation = await screen.findByRole("region", {name:"World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name:"World conversation transcript"})).toHaveAttribute("aria-busy","false"));
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target:{value:"Add a cue to this Scene."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · (Change|Question)$/));
    fireEvent.click(within(conversation).getByRole("button", {name:"Request a Plan change"}));
    const send = within(conversation).getByRole("button", {name:"Propose edit"});
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(current.post).toHaveBeenCalledTimes(1));
    expect(current.post.mock.calls[0]![0].playable_target).toMatchObject({kind:"scene",id:"scene:dogfood-smoke"});
    const composer = within(conversation).getByLabelText("Message DungeonBuddy");
    fireEvent.change(composer, {target:{value:"My newer unsent Scene instruction."}});
    expect(send).toBeDisabled();
    fireEvent.click(send);
    expect(current.post).toHaveBeenCalledTimes(1);
    await act(async () => {release(); await current.post.mock.results[0]!.value;});
    await screen.findByRole("textbox", {name:"Suggestion text"});
    expect(composer).toHaveValue("My newer unsent Scene instruction.");
    expect(editor.getJSON()).toEqual(before);
    expect(current.readSaved().markdown).toBe(source);
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(0);
    expect(current.ordinaryPrepare).not.toHaveBeenCalled();
    expect(current.ordinaryCommit).not.toHaveBeenCalled();
  } finally {release(); view.unmount(); sessionStorage.clear();}
});

it("refuses Scene Save when the selected Scene changes during preparation", async () => {
  const source = protectedScenePlanMarkdown + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:second -->\n### Second scene\n\nSecond scene body.\n";
  await currentSceneBodyRoundTrip(source, "scene:dogfood-smoke",
    "A clearly synthetic scene used only to verify the local Plan-to-Play path. No campaign canon.\n\nOne reviewed cue.",
    "A clearly synthetic scene used only to verify the local Plan-to-Play path. No campaign canon.\n",
    () => {}, "scene");
});

it("saves a Scene while preserving both Option identities and edges", async () => {
  const source = multiParagraphProtectedScenePlanMarkdown.replace(
    "kind=option id=option:smoke -->", "kind=option id=option:smoke activates=beat:smoke -->")
    + "\n<!-- dmb-playable-element:v2 kind=option id=option:wait suppresses=beat:smoke -->\n- Wait by the gate.\n";
  await currentSceneBodyRoundTrip(source, "scene:smoke", "Scene body.\n\nA reviewed cue.", "Scene body.\n", markdown => {
    expect(markdown).toContain("id=option:smoke activates=beat:smoke");
    expect(markdown).toContain("id=option:wait suppresses=beat:smoke");
    expect(markdown).toContain("First option paragraph with [the guide](dmb-node:node:guide).");
    expect(markdown).toContain("Second option paragraph.");
    expect(markdown).toContain("Wait by the gate.");
  });
});

it("keeps a native Plan suggestion read-only in Play and reviewable after returning", async () => {
  setupWorldApi();
  const source = "Opening image: three lantern flashes ripple across the eastern ridge.\n";
  const current = setupPlanAuthoringIntegration(planRecord(), source, "A lone watcher keeps vigil.");
  const location = `/plan?world=${worldId}&documentId=${documentId}`;
  window.history.replaceState({}, "", location);
  const view = render(<StrictMode><SelectedWorldProvider locationSnapshot={location}><SwitchableNativeIntegrationPage /></SelectedWorldProvider></StrictMode>);
  try {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
    act(() => editor.commands.setTextSelection(15));
    const before = editor.getJSON();
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    const conversation = await screen.findByRole("region", {name: "World conversation"});
    await waitFor(() => expect(within(conversation).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
    fireEvent.change(within(conversation).getByLabelText("Message DungeonBuddy"), {target: {value: "Add a watcher to the Plan."}});
    fireEvent.click(within(conversation).getByText(/^(Automatic|Plan change) · Change$/));
    fireEvent.click(within(conversation).getByRole("button", {name: "Request a Plan change"}));
    const propose = within(conversation).getByRole("button", {name: "Propose edit"});
    await waitFor(() => expect(propose).toBeEnabled());
    fireEvent.click(propose);
    await screen.findByRole("textbox", {name: "Suggestion text"});
    expect(editor.getJSON()).toEqual(before);
    expect(current.readSaved().markdown).toBe(source);
    fireEvent.click(screen.getByRole("button", {name: "Switch surface"}));
    fireEvent.click((await screen.findAllByRole("button", {name: "Open", exact: true}))[0]!);
    await screen.findByText("Add a watcher to the Plan.");
    expect(await screen.findByText("Open the suggestion’s original page to review it.")).toBeVisible();
    expect(screen.queryByRole("textbox", {name: "Suggestion text"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Save", exact: true})).not.toBeInTheDocument();
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(0);
    expect(current.readSaved().markdown).toBe(source);
    fireEvent.click(screen.getByRole("button", {name: "Switch surface"}));
    await screen.findByTestId("world-owned-plan-markdown-editor");
    const review = await screen.findByRole("region", {name: "Suggestion review"});
    fireEvent.click(within(review).getByRole("button", {name: "Save", exact: true}));
    await waitFor(() => expect(current.readReview()?.state).toBe("applied"));
    expect(current.readSaved().markdown).toContain("A lone watcher keeps vigil.");
    expect(current.commands.mock.calls.filter(call => call[2].operation === "confirm")).toHaveLength(1);
  } finally {
    view.unmount();
    sessionStorage.clear();
  }
});
