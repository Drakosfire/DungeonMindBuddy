import { chooseAdventure } from "../test/chooseAdventure";
import { announceWorkspaceInventoryChange } from "../workspaceLifecycle/workspaceInventoryChange";
import * as turnApi from "../api/worldTurnApi";
import {useTourNavigationRegistry,navigationScope} from '../guidedTour/Navigation';
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { createHash, webcrypto } from "node:crypto";
import { StrictMode,useLayoutEffect,useSyncExternalStore, type ReactNode } from "react";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import type { Editor } from "@tiptap/core";
import * as layoutModule from "../tiptap/pageComposer/presentation";
import { presentationFingerprint, projectPresentation } from "../tiptap/pageComposer/presentation";

vi.mock("../api/buildDocumentProposalApi", async original => ({
  ...await original<typeof import("../api/buildDocumentProposalApi")>(), listBuildProposals: async () => [],
}));

import * as liveApi from "../api/liveApi";
import * as hostedAuth from "../auth/HostedAuthGate";
import * as looseEndsApi from "../adventure/looseEnds/looseEndsApi";
import * as opportunitiesApi from "../adventure/looseEnds/opportunitiesApi";
import { BrowserReplyTiming } from "../agentInteraction/browserReplyTiming";
import * as conversationLibraryApi from "../api/conversationLibraryApi";
import * as markdownSafety from "../tiptap/markdown/semanticMarkdownSafety";
import * as markdownImporter from "../tiptap/markdown/markdownToTiptap";
import { defaultMarkdownDocumentAdapter } from "../tiptap/MarkdownDocumentAdapter";
import { SelectedWorldProvider, useSelectedWorld, useSelectedWorldAdmission } from "../selectedWorld/SelectedWorldContext";
import { getAppLocationSnapshot, navigatePrimaryAppHref, subscribeAppLocation } from "../chrome/appNavigation";
import type { AgentInteractionTrace, WorldOwnedCommittedRevisionV2, WorldOwnedPlanRecordV2, WorldAgentConversationHistoryResponse, WorldAgentConversationHistoryTurnV3 } from "../api/types";
import { PeekRegionProvider, PeekRegionSlot } from "../surfaceInteraction/peekHost";
import { LegacyProjectionHostAdapter } from "./projection/LegacyProjectionHostAdapter";
import { PlanSurfacePage } from "./PlanSurfacePage.testHost";
import { planDocumentDraftKey, readSelectedPlanDraft, worldPlanLocalDraftKey } from "./clearTrashedPlanRecovery";
import { GuidedTourProvider, useGuidedTour } from "../guidedTour/GuidedTour";
import { createWalkthrough, reduceTour } from "../guidedTour/protocol";
import { readWalkthrough, writeWalkthrough } from "../guidedTour/storage";
import { WorldGraphLensProvider } from "../graphLens/WorldGraphLensContext";
import { WorldGraphLensProjectionProvider } from "../graphLens/useWorldGraphLensProjection";
import { AgentInteractionProvider, useAgentInteraction } from "../agentInteraction/AgentInteractionProvider";
import { AgentInteractionChrome } from "../agentInteraction/AgentInteractionChrome";
import { AskPluginSlotProvider } from "../agentInteraction/AskPluginSlot";
import { useDiscussionOrigin, WorldAgentConversation, WorldAgentConversationProvider } from "../agentInteraction/WorldAgentConversation";
import type { WorldPlanAgentTurnRequestV1, WorldPlanAgentTurnResponse, WorldPlanAgentPlanContextV2, WorldPlanGraphAnswerContextStatusV1, WorldPlanGraphExecutionProjectionV1 } from "../api/types";
import {
  activeThreadStorageKey,
  createAgentInteractionThread,
  loadAgentThreadById,
  persistAgentThread,
  threadIndexStorageKey,
  threadStorageKey,
} from "../agentInteraction/agentInteractionStorage";

const planEncounterCapture=vi.hoisted(()=>({context:null as import('../combat/sceneTemplatesApi').PlanEncounterContext|null}));
vi.mock('../combat/combatProjection',async importOriginal=>{
 const actual=await importOriginal<typeof import('../combat/combatProjection')>();
 return {...actual,useCombatProjection:(...args:Parameters<typeof actual.useCombatProjection>)=>{if(args[0]==='plan')planEncounterCapture.context=args[2] as import('../combat/sceneTemplatesApi').PlanEncounterContext|null;return actual.useCombatProjection(...args);}};
});
const planImageHostCapture = vi.hoisted(() => ({ props: null as any }));
vi.mock("../agentInteraction/WorldAgentConversation", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../agentInteraction/WorldAgentConversation")>();
  return { ...actual, WorldPlanConversationRegistration: (props: any) => {
    planImageHostCapture.props = props;
    return <actual.WorldPlanConversationRegistration {...props} />;
  } };
});
const mediaWizardCapture = vi.hoisted(() => ({ props: null as any }));
vi.mock("../media/MediaImageWizard", () => ({ MediaImageWizard: (props: any) => { mediaWizardCapture.props = props; return <div aria-label="Synthetic Image Studio" />; } }));

const chromeCapture = vi.hoisted(() => ({ editorTools: null as unknown }));

vi.mock("../chrome/AppChrome", async () => {
  const { SurfaceContextHost, SurfaceContextProvider, useSurfaceContributions } = await import("../surfaceInteraction/contextHost");
  function ContextIdentityProbe() {
    const contributions = useSurfaceContributions();
    return <output data-testid="world-plan-context-identity">{contributions["plan-world-context"]?.surfaceIdentity.instanceKey ?? "none"}</output>;
  }
  return {
    AppChrome: ({ children }: { children: ReactNode }) => (
        <SurfaceContextProvider>
          <div>
            <SurfaceContextHost />
            <ContextIdentityProbe />
            {children}
          </div>
        </SurfaceContextProvider>
    ),
  };
});

vi.mock("./config/planSurfaceConfig", async importOriginal => ({
  ...await importOriginal<typeof import("./config/planSurfaceConfig")>(),
  SHOW_PLAN_INLINE_TOOLBAR: true,
}));

vi.mock("../tiptap/MarkdownEditorToolbar", async (original) => {
  const actual = await original<typeof import("../tiptap/MarkdownEditorToolbar")>();
  return {
    ...actual,
    MarkdownEditorToolbar: (props: Parameters<typeof actual.MarkdownEditorToolbar>[0]) => {
      chromeCapture.editorTools = { tools: props.model };
      // Exercise retained authoring commands independently of hosted visibility.
      return <actual.MarkdownEditorToolbar {...props} />;
    },
  };
});

let navbarActions: {onTitleChange: (title: string) => void; onSave: () => void};

vi.mock("./components/PlanDocumentNavbarControls", async importOriginal => {
  const actual = await importOriginal<typeof import("./components/PlanDocumentNavbarControls")>();
  return {
    PlanDocumentNavbarControls: (props: Parameters<typeof actual.PlanDocumentNavbarControls>[0]) => {
      navbarActions = props;
      return <actual.PlanDocumentNavbarControls {...props} />;
    },
  };
});

const worldId = "of-conks-cons-demo";

function capturedPlanControls() {
  const tools = chromeCapture.editorTools as {
    tools: { sections: Array<{
      id: string;
      panel?: ReactNode;
      actions: Array<{ label: string; onClick: () => void }>;
    }> };
  };
  const { onTitleChange, onSave } = navbarActions;
  return {
    changeTitle: (event: { target: { value: string } }) => onTitleChange(event.target.value),
    save: onSave,
    bold: tools.tools.sections.flatMap((section) => section.actions).find((action) => action.label === "Bold")!.onClick,
  };
}

function worldPlanRecord(id: string, owner: string, revision = 1): WorldOwnedPlanRecordV2 {
  return {
    schema_version: "dmb_world_owned_plan_record_v2",
    scope_mode: "world",
    document_id: id,
    title: "Plan",
    campaign_id: null,
    world_id: owner,
    target_session: null,
    kind: "plan",
    target_relpath: `out/workspace/plan/${id}.md`,
    status: "active",
    content_status: "committed",
    revision,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

function managedContext(owner: string) {
  return {
    schema_version: "dmb_managed_world_plan_context_v2" as const,
    scope_mode: "world" as const,
    world_id: owner,
    campaign_id: null,
    session: null,
    authoritative: false,
    generated_at: "2026-01-01T00:00:00Z",
    derived_from: ["managed_world_container"],
    timeline: [],
  };
}

async function openPlanToolboxTab(name: string) {
  const toolbox = await screen.findByRole("button", { name: "Toolbox", exact: true });
  fireEvent.click(toolbox);
  const tools = within(await screen.findByRole("navigation", { name: "Toolbox tools" }));
  fireEvent.click(tools.getByRole("button", { name, exact: true }));
}

function VerifiedPlanPage() {
  const selected = useSelectedWorld();
  return selected.kind === "managed" ? (
    <AgentInteractionProvider>
      <PlanSurfacePage />
      <PublicationProbe />
      <LegacyProjectionHostAdapter />
    </AgentInteractionProvider>
  ) : <span>{selected.kind}</span>;
}

function AgentEnabledPlanPage() {
  const selected = useSelectedWorld();
  return selected.kind === "managed" ? (
    <AgentInteractionProvider>
      <AskPluginSlotProvider>
        <PlanSurfacePage />
        <AgentInteractionChrome />
        <LegacyProjectionHostAdapter />
      </AskPluginSlotProvider>
    </AgentInteractionProvider>
  ) : <span>{selected.kind}</span>;
}

function WorldHostedPlanPage() {
  const selected = useSelectedWorld();
  if (selected.kind !== "managed") return <span>{selected.kind}</span>;
  return <AgentInteractionProvider><AskPluginSlotProvider>
    <WorldAgentConversationProvider worldId={selected.worldId}>
      <PlanSurfacePage /><AgentInteractionChrome />
      <WorldAgentConversation surface="plan" worldId={selected.worldId} worldName="Of Conks" />
    </WorldAgentConversationProvider>
  </AskPluginSlotProvider></AgentInteractionProvider>;
}

function GraphEnabledAgentPlanPage({ owner }: { owner: string }) {
  return (
    <WorldGraphLensProvider planCampaignId={owner} managedWorldId={owner} focusOptions={[]}>
      <WorldGraphLensProjectionProvider defaultCampaignId={owner}>
        <AgentEnabledPlanPage />
      </WorldGraphLensProjectionProvider>
    </WorldGraphLensProvider>
  );
}

async function openPlanConversation() {
  // The surface shell exists while its selected snapshot is still loading.
  // Wait for the actual document tools before opening the shared dock.
  await screen.findByTestId("markdown-editor-toolbar");
  fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
  const region = await screen.findByRole("region", { name: "World conversation" });
  await waitFor(() => expect(within(region).getByRole("region", {name: "World conversation transcript"})).toHaveAttribute("aria-busy", "false"));
  return region;
}

it("scans for pending applications once on admission and checks again before saving", async () => {
  const record = mockSavedPlanForAgent();
  const marker = "unrelated-storage-entry";
  localStorage.setItem(marker, "unrelated");
  const keys = vi.spyOn(Storage.prototype, "key");
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const save = await screen.findByRole("button", { name: "Save Adventure" });
  await waitFor(() => expect(save).toBeEnabled());
  const visits = () => keys.mock.results.filter(result => result.value === marker).length;
  expect(visits()).toBe(1);
  const hold = { world_id: worldId, document_id: record.document_id, action_id: "action", application_id: "application" };
  localStorage.setItem(`dmb:plan-application-hold:v1:${worldId}:${record.document_id}:action:application`, JSON.stringify(hold));
  fireEvent.click(save);
  expect(visits()).toBe(2);
  expect(prepare).not.toHaveBeenCalled();
});

it("checks a pending application added while resolving a Plan conflict", async () => {
  const record = mockSavedPlanForAgent();
  localStorage.setItem(worldPlanLocalDraftKey(worldId), JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: record.document_id, revision: 6, title: "Older draft", markdown: savedAgentPlanText,
  }));
  const review = await import("../api/planAuthoringReviewApi");
  const read = vi.spyOn(review, "readPlanAuthoringReview").mockRejectedValue(new Error("Receipt not yet available"));
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const resolve = await screen.findByRole("button", { name: "Use saved Plan version" });
  const hold = { world_id: worldId, document_id: record.document_id, action_id: "action", application_id: "application" };
  localStorage.setItem(`dmb:plan-application-hold:v1:${worldId}:${record.document_id}:action:application`, JSON.stringify(hold));
  fireEvent.click(resolve);
  await waitFor(() => expect(read).toHaveBeenCalledWith(worldId, hold.action_id));
});

it.each([
  ["world_id", "other-world"],
  ["document_id", "other-document"],
  ["campaign_id", "longmont-c2"],
  ["kind", "worldbuilding_source"],
  ["status", "archived"],
  ["revision", 8],
] as const)("rejects a Plan snapshot with mismatched %s before displaying its content", async (field, value) => {
  const record = mockSavedPlanForAgent();
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValueOnce({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record: { ...record, [field]: value },
    markdown: "Unverified content",
    content_sha256: "b".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: record.revision,
  });
  render(<SelectedWorldProvider locationSnapshot={window.location.pathname + window.location.search}><VerifiedPlanPage /></SelectedWorldProvider>);
  await screen.findByText(/This Adventure is unavailable in the selected World/);
  expect(screen.queryByText("Unverified content")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Toolbox", exact: true })).toBeVisible();
  expect(liveApi.getWorldOwnedPlanSnapshot).toHaveBeenCalledTimes(1);
});

it.each(["blank", "saved"])("recovers from a rejected Adventure into a %s Adventure", async target => {
  const record = mockSavedPlanForAgent();
  const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
  const snapshot = await read(record.document_id);
  read.mockClear();
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=rejected`);
  const key = worldPlanLocalDraftKey(worldId);
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: "rejected", revision: 6, title: "Earlier draft", markdown: "Private edits",
  }));
  read.mockResolvedValueOnce({ ...snapshot, record: { ...record, document_id: "rejected", world_id: "other" },
    markdown: "Unverified content" });
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  await screen.findByText("Couldn’t load Adventure");
  expect(screen.queryByText("Save needs attention")).toBeNull();
  const selector = screen.getByLabelText("Load Adventure");
  expect(selector).toBeEnabled();
  if (target === "blank") {
    fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
    expect(read).toHaveBeenCalledTimes(1);
  } else {
    await chooseAdventure(record.document_id, selector);
    await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
  }
  await waitFor(() => expect(screen.getByLabelText("Load Adventure")).toBeEnabled());
  expect(screen.queryByText("Couldn’t load Adventure")).toBeNull();
  expect(localStorage.getItem(planDocumentDraftKey(key, "rejected"))).toContain("Private edits");
  expect(screen.getByLabelText("Load Adventure")).toHaveValue(target === "blank" ? "" : record.document_id);
  expect(window.location.search).not.toContain("rejected");
  expect(screen.queryByText("Unverified content")).toBeNull();
});

it.each(["blank", "saved"])("resumes a pending first save before leaving a rejected Adventure for %s", async target => {
  const record = mockSavedPlanForAgent();
  const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
  const snapshot = await read(record.document_id);
  read.mockClear();
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=rejected`);
  const key = worldPlanLocalDraftKey(worldId);
  const first_save = { id: "prior-attempt", title: "Private draft" };
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: null, local_draft_id: `local-plan:${worldId}:prior`, revision: null,
    title: first_save.title, markdown: "Private edits", first_save,
  }));
  read.mockResolvedValueOnce({ ...snapshot, record: { ...record, world_id: "other" } });
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  await screen.findByText("Couldn’t load Adventure");
  if (target === "blank") fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
  else await chooseAdventure(record.document_id);
  await screen.findByText("Private edits");
  expect(JSON.parse(localStorage.getItem(key)!)).toMatchObject({ first_save, markdown: "Private edits" });
  expect(read).toHaveBeenCalledTimes(1);
});

it.each([false, true])("opens an editable starter card and autosaves its first text (title first: %s)", async titleFirst => {
  mockSavedPlanForAgent();
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockImplementation(async request => ({
    ...worldPlanRecord("first-card", worldId), title: request.title, content_status: "draft",
  }));
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Stop at writer"));
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const card = await screen.findByRole("region", { name: "Focused card" });
  expect(screen.getByRole("button", { name: "Show card: Untitled card" })).toHaveAttribute("aria-current", "true");
  expect(screen.queryByRole("button", { name: "Prepare for Play" })).toBeNull();
  expect(create).not.toHaveBeenCalled();
  const { editor } = card.querySelector(".ProseMirror") as HTMLElement & { editor: Editor };
  if (titleFirst) {
    fireEvent.change(screen.getByLabelText("Adventure title"), { target: { value: "Ferry" } });
    await waitFor(() => expect(create).toHaveBeenCalledOnce(), {timeout: 2000});
    await screen.findByText("Saved");
  }
  expect(editor.state.selection.$from.parent.type.name).toBe("paragraph");
  act(() => { editor.commands.insertContent("The ferryman waits."); });
  act(() => { editor.commands.undo(); });
  expect(screen.getByRole("button", { name: "Import outline" })).toBeVisible();
  if (!titleFirst) expect(screen.getByRole("button", { name: "Save Adventure" })).toBeDisabled();
  else expect(screen.getByText("Saved")).toBeVisible();
  act(() => { editor.commands.redo(); });
  await waitFor(() => expect(prepare).toHaveBeenCalledOnce(), {timeout: 2500});
  expect(create).toHaveBeenCalledOnce();
  const body = prepare.mock.calls[0]![0].markdown;
  expect(body).toMatch(/kind=beat .*## Untitled parent card.*kind=scene .*### Untitled card.*The ferryman waits\./s);
});

it("edits the starter outline from both right-click menus and keeps selection after allocation", async () => {
  mockSavedPlanForAgent();
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  vi.spyOn(liveApi, "createWorldOwnedPlan").mockImplementation(async request => ({
    ...worldPlanRecord("outline-card", worldId), title: request.title, content_status: "draft",
  }));
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Stop at writer"));
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const card = await screen.findByRole("region", { name: "Focused card" });
  const dom = card.querySelector(".ProseMirror") as HTMLElement & { editor: Editor };
  const editor = dom.editor;
  vi.spyOn(editor.view, "posAtCoords").mockImplementation(() => ({pos: editor.state.selection.from, inside: 0}));
  const menu = (target: HTMLElement, name: string) => {
    fireEvent.contextMenu(target, {clientX: 10, clientY: 10});
    fireEvent.click(screen.getByRole("menuitem", {name, exact:true}));
  };
  menu(dom, "Add Card");
  const scenes = () => screen.getAllByRole("button", {name:/^Show card:/});
  expect(scenes()).toHaveLength(2);
  expect(scenes()[1]).toHaveAttribute("aria-current", "true");
  act(() => { editor.commands.undo(); });
  expect(scenes()).toHaveLength(1);
  expect(screen.getByRole("button", {name:"Import outline"})).toBeVisible();
  act(() => { editor.commands.redo(); });
  expect(scenes()).toHaveLength(2);
  fireEvent.click(scenes()[1]);
  expect(editor.state.selection.$from.parent.type.name).toBe("paragraph");
  act(() => { editor.commands.insertContent("A boat appears."); });
  fireEvent.doubleClick(scenes()[1]);
  const rename = screen.getByRole("textbox", {name:"Card title"});
  expect(screen.queryByText("Rename card")).toBeNull();
  fireEvent.change(rename, { target: {value:"Boat"} });
  fireEvent.keyDown(rename, {key:"Enter"});
  expect(scenes()[1]).toHaveAccessibleName("Show card: Boat");
  menu(scenes()[1], "Insert Card Before");
  expect(scenes()[2]).toHaveAccessibleName("Show card: Boat");
  expect(scenes()[1]).toHaveAttribute("aria-current", "true");
  act(() => { editor.commands.insertContent("On the road."); });
  menu(dom, "Add Parent Card");
  expect(scenes()).toHaveLength(4);
  expect(screen.getAllByRole("button", { name:/Toggle parent card:/ })).toHaveLength(2);
  await waitFor(() => expect(prepare).toHaveBeenCalledOnce(), {timeout:2500});
  expect(scenes()[3]).toHaveAttribute("aria-current", "true");
  expect(prepare.mock.calls[0]![0].markdown).toMatch(/On the road\..*### Boat.*A boat appears\./s);
});

it("opens a choice from the first card and clears a stale editor menu on navigation", async () => {
  mockSavedPlanForAgent();
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const card = await screen.findByRole("region", { name: "Focused card" });
  const dom = card.querySelector(".ProseMirror") as HTMLElement & { editor: Editor };
  vi.spyOn(dom.editor.view, "posAtCoords").mockImplementation(() => ({pos: dom.editor.state.selection.from, inside: 0}));
  fireEvent.contextMenu(dom);
  fireEvent.click(screen.getByRole("menuitem", {name:"Add Choice"}));
  expect(screen.getByRole("form", {name:"Add a card choice"})).toBeVisible();
  fireEvent.click(within(screen.getByRole("form", {name:"Add a card choice"})).getByRole("button", {name:"Cancel"}));
  fireEvent.click(screen.getByRole("button", {name:"Add card to outline"}));
  fireEvent.contextMenu(dom);
  expect(screen.getByRole("menuitem", {name:"Add Card"})).toBeVisible();
  fireEvent.click(screen.getAllByRole("button", {name:/^Show card:/})[0]);
  expect(screen.queryByRole("menuitem", {name:"Add Card"})).toBeNull();
});

it("edits a single card heading inline, cancels with Escape and commits on blur", async () => {
  mockSavedPlanForAgent();
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const paper = await screen.findByRole("region", {name:"Focused card"});
  const heading = () => within(paper).getByRole("heading", { name:"Untitled card" });
  const input = () => screen.getByRole("textbox", {name:"Card title"});
  fireEvent.click(heading());
  expect(input()).toHaveFocus();
  fireEvent.change(input(), {target:{value:"Discard"}});
  fireEvent.keyDown(input(), {key:"Escape"});
  expect(screen.queryByRole("textbox", {name:"Card title"})).toBeNull();
  fireEvent.click(heading());
  fireEvent.change(input(), {target:{value:"The dock"}});
  fireEvent.blur(input());
  expect(screen.getByRole("button", {name:"Show card: The dock"})).toBeVisible();
  fireEvent.click(screen.getByRole("button", {name:"Untitled parent card"}));
  fireEvent.change(input(), {target:{value:"The harbour"}});
  fireEvent.keyDown(input(), {key:"Enter"});
  expect(screen.getByRole("button", {name:"Toggle parent card: The harbour"})).toBeVisible();
  expect(screen.queryByRole("button", {name:"Rename"})).toBeNull();
});

it.each([true, false])("preserves the parent card title through allocation (blur during save: %s)", async blurDuringSave => {
  mockSavedPlanForAgent();
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockImplementation(async request => {
    await gate;
    return { ...worldPlanRecord("parent-card", worldId), title: request.title, content_status: "draft" as const };
  });
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Stop at writer"));
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const paper = await screen.findByRole("region", {name:"Focused card"});
  const dom = paper.querySelector(".ProseMirror") as HTMLElement & {editor: Editor};
  if (blurDuringSave) act(() => { dom.editor.commands.insertContent("Morning fog."); });
  else fireEvent.change(screen.getByLabelText("Adventure title"), {target:{value:"Morning fog"}});
  fireEvent.click(screen.getByRole("button", {name:"Untitled parent card"}));
  const input = screen.getByRole("textbox", {name:"Card title"});
  fireEvent.change(input, {target:{value:"Harbour"}});
  await waitFor(() => expect(create).toHaveBeenCalledOnce(), {timeout:2000});
  if (blurDuringSave) fireEvent.blur(input);
  await act(async () => { release(); await gate; });
  await waitFor(() => expect(window.location.search).toContain("parent-card"));
  if (!blurDuringSave) {
    expect(screen.getByRole("textbox", {name:"Card title"})).toHaveValue("Harbour");
    fireEvent.blur(input);
  }
  expect(screen.getByRole("button", {name:"Toggle parent card: Harbour"})).toBeVisible();
  if (blurDuringSave) {
    await waitFor(() => expect(prepare).toHaveBeenCalled(), {timeout:2000});
    expect(prepare.mock.calls[0]![0].markdown).toContain("## Harbour");
  }
});

it("can switch an untouched starter card to outline import and back", async () => {
  mockSavedPlanForAgent();
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  fireEvent.click(await screen.findByRole("button", { name: "Import outline" }));
  expect(screen.queryByRole("region", { name: "Focused card" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Start with a card" }));
  expect(await screen.findByRole("region", { name: "Focused card" })).toBeVisible();
});

it.each(["timer", "switch", "failure", "newer edit", "body"])("autosaves a first Adventure before leaving (%s)", async mode => {
  const target = mockSavedPlanForAgent();
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  const draft = { ...worldPlanRecord("new-adventure", worldId), title: "My opening", content_status: "draft" as const };
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockResolvedValue(draft);
  const rename = vi.spyOn(liveApi, "renameAdventureDraft").mockResolvedValue({ ...draft, title: "Next edit", revision: 2 });
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Body save failed"));
  if (mode === "failure") create.mockRejectedValueOnce(new Error("Create failed"));
  if (mode === "body") localStorage.setItem(worldPlanLocalDraftKey(worldId), JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: null, revision: null, title: "", markdown: "Opening scene",
  }));
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const title = await screen.findByLabelText("Adventure title");
  expect(create).not.toHaveBeenCalled();
  fireEvent.change(title, { target: { value: draft.title } });
  if (mode !== "timer") {
    await chooseAdventure(target.document_id);
  }
  if (mode === "newer edit") fireEvent.change(title, { target: { value: "Next edit" } });
  if (mode === "failure" || mode === "body") {
    await screen.findByText(mode === "failure" ? "Create failed" : "Body save failed");
    expect(screen.getByLabelText("Adventure title")).toHaveValue(draft.title);
  } else if (mode === "switch") {
    await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue(target.title));
  } else {
    await waitFor(() => expect(window.location.search).toContain(draft.document_id), { timeout: 2000 });
    expect(screen.getByLabelText("Adventure title")).toHaveValue(mode === "timer" ? draft.title : "Next edit");
  }
  expect(create).toHaveBeenCalledTimes(1);
  expect(liveApi.getWorldOwnedPlanSnapshot).toHaveBeenCalledTimes(mode === "switch" ? 1 : 0);
  if (mode === "newer edit") {
    await waitFor(() => expect(rename).toHaveBeenCalledWith(draft.document_id, worldId, "Next edit", 1), { timeout: 2000 });
    expect(screen.getByLabelText("Adventure title")).toHaveValue("Next edit");
  }
  if (mode === "body") expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ markdown: "Opening scene" }));
  else expect(prepare).not.toHaveBeenCalled();
});

it.each([true, false])("verifies a lost Adventure rename reply against the exact draft (match %s)", async matches => {
  const record = { ...mockSavedPlanForAgent(), content_status: "draft" as const };
  const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
  const snapshot = { ...await read(record.document_id), record, markdown: "" };
  read.mockResolvedValueOnce(snapshot).mockResolvedValue({
    ...snapshot, loaded_revision: record.revision + 1,
    record: { ...record, title: matches ? "Renamed" : "Elsewhere", revision: record.revision + 1 },
  });
  vi.spyOn(liveApi, "renameAdventureDraft").mockRejectedValue(new TypeError("Lost rename reply"));
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  fireEvent.change(await screen.findByLabelText("Adventure title"), { target: { value: "Renamed" } });
  fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
  if (matches) await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue(""));
  else {
    await screen.findByText("Lost rename reply");
    expect(screen.getByLabelText("Adventure title")).toHaveValue("Renamed");
  }
});


it.each(["Load", "New"])("reopens the autosaved title from the server after %s", async action => {
  const target = mockSavedPlanForAgent();
  const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
  const snapshot = await read(target.document_id);
  read.mockClear();
  const draft = { ...worldPlanRecord("autosaved", worldId), title: "First scene", content_status: "draft" as const };
  vi.spyOn(liveApi, "createWorldOwnedPlan").mockImplementation(async () => {
    vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({ world_id: worldId, records: [target, draft] });
    return draft;
  });
  read.mockImplementation(async id => id === draft.document_id
    ? { ...snapshot, record: draft, markdown: "", loaded_revision: draft.revision } : snapshot);
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  fireEvent.change(await screen.findByLabelText("Adventure title"), { target: { value: draft.title } });
  if (action === "New") fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
  else await chooseAdventure(target.document_id);
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue(action === "New" ? "" : target.title));
  await chooseAdventure(draft.document_id);
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue(draft.title));
  expect(read).toHaveBeenLastCalledWith(draft.document_id);
});

it("loads saved Adventures only when requested and refreshes the requested list after Trash changes", async () => {
  const record = mockSavedPlanForAgent();
  const other = { ...record, document_id: "other-adventure", title: "Other Adventure" };
  const inventory = vi.mocked(liveApi.listWorldOwnedPlans);
  inventory.mockRejectedValueOnce(new Error("Inventory unavailable"))
    .mockResolvedValueOnce({ world_id: worldId, records: [record, other] })
    .mockResolvedValueOnce({ world_id: worldId, records: [record] });
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const trigger = await screen.findByRole("button", { name: "Load Adventure" });
  await waitFor(() => expect(trigger).toBeEnabled());

  act(() => announceWorkspaceInventoryChange(worldId));
  expect(inventory).not.toHaveBeenCalled();
  fireEvent.click(trigger);
  fireEvent.click(await screen.findByRole("button", { name: "Retry loading saved Adventures" }));
  const dialog = screen.getByRole("dialog", { name: "Saved adventures" });
  expect(await within(dialog).findByRole("button", { name: other.title })).toBeVisible();
  expect(inventory.mock.calls).toEqual([[worldId], [worldId]]);

  fireEvent.click(within(dialog).getByRole("button", { name: "Close adventure picker" }));
  fireEvent.click(trigger);
  expect(within(dialog).getByRole("button", { name: other.title })).toBeVisible();
  expect(inventory).toHaveBeenCalledTimes(2);
  act(() => announceWorkspaceInventoryChange("another-world"));
  expect(inventory).toHaveBeenCalledTimes(2);
  act(() => announceWorkspaceInventoryChange(worldId));
  await waitFor(() => expect(within(dialog).queryByRole("button", { name: other.title })).toBeNull());
  expect(inventory).toHaveBeenCalledTimes(3);
  expect(trigger).toHaveValue(record.document_id);
});

it("opens an exact hosted Plan with one snapshot and no context request", async () => {
  mockSavedPlanForAgent();
  const { records: [world] } = await liveApi.listWorldContainers();
  vi.spyOn(liveApi, "getHostedWorldContainer").mockResolvedValue(world);
  vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
    status: "authenticated", subject: "plan-admission-test", displayName: null,
  });
  render(<SelectedWorldProvider locationSnapshot={window.location.pathname + window.location.search}><AgentEnabledPlanPage /></SelectedWorldProvider>);

  await screen.findByText("The keeper waits beneath the black arch.");
  expect(liveApi.getWorldOwnedPlanSnapshot).toHaveBeenCalledExactlyOnceWith(savedAgentPlanId);
  expect(liveApi.getManagedWorldPlanContext).not.toHaveBeenCalled();
});

it("keeps a remembered hosted Plan locked on snapshot denial and retries the exact Plan", async () => {
  const record = mockSavedPlanForAgent();
  const { records: [world] } = await liveApi.listWorldContainers();
  vi.spyOn(liveApi, "getHostedWorldContainer").mockResolvedValue(world);
  vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
    status: "authenticated", subject: "plan-admission-test", displayName: null,
  });
  const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
  read.mockRejectedValueOnce(new Error("Saved Plan denied"));
  const location = `/adventure?world=${worldId}`;
  window.history.replaceState({}, "", location);
  const draftKey = worldPlanLocalDraftKey(worldId, "account:plan-admission-test");
  const journal = JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: record.title,
    markdown: savedAgentPlanText,
    revision: record.revision,
  });
  localStorage.setItem(draftKey, journal);
  render(<SelectedWorldProvider locationSnapshot={location}><AgentEnabledPlanPage /></SelectedWorldProvider>);

  expect(await screen.findByText("Saved Plan denied")).toBeVisible();
  expect(localStorage.getItem(draftKey)).toBe(journal);
  expect(screen.queryByRole("button", { name: "Save Adventure" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Retry Plan load" }));
  await waitFor(() => {
    expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled();
    expect(screen.getByText("The keeper waits beneath the black arch.")).toBeVisible();
  });
  expect(read.mock.calls.map(([id]) => id)).toEqual([record.document_id, record.document_id]);
  expect(liveApi.getManagedWorldPlanContext).not.toHaveBeenCalled();
});

it.each([true, false])("starts a remembered Plan snapshot before context completes (valid World: %s)", async (validWorld) => {
  const record = mockSavedPlanForAgent();
  const location = `/plan?world=${worldId}`;
  window.history.replaceState({}, "", location);
  localStorage.setItem(`dmb:world-plan-local-draft:v2:${worldId}`, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: record.title,
    markdown: savedAgentPlanText,
    revision: record.revision,
  }));
  let resolveContext!: (value: Awaited<ReturnType<typeof liveApi.getManagedWorldPlanContext>>) => void;
  vi.mocked(liveApi.getManagedWorldPlanContext).mockReturnValueOnce(new Promise(resolve => {
    resolveContext = resolve;
  }));
  if (!validWorld) vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockRejectedValueOnce(new Error("Snapshot failed first"));
  const view = render(
    <SelectedWorldProvider locationSnapshot={location}><AgentEnabledPlanPage /></SelectedWorldProvider>,
  );

  await waitFor(() => expect(liveApi.getWorldOwnedPlanSnapshot)
    .toHaveBeenCalledExactlyOnceWith(record.document_id, expect.any(AbortSignal)));
  const signal = vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mock.calls[0][1];
  expect(liveApi.getManagedWorldPlanContext).toHaveBeenCalledWith(worldId, signal);
  expect(screen.getByText("Loading World Plan…")).toBeVisible();
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).not.toBeVisible();
  await act(async () => resolveContext(managedContext(validWorld ? worldId : "another-world")));
  if (validWorld) {
    expect(await screen.findByText("The keeper waits beneath the black arch.")).toBeVisible();
  } else {
    expect(await screen.findByText("Managed Plan context does not match the selected World.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Retry Plan load" })).toBeVisible();
    expect(signal?.aborted).toBe(true);
  }
  view.unmount();
  expect(signal?.aborted).toBe(true);
});

it.each([true, false])("reopens the exact hosted Plan on Back and Forward (explicit World: %s)", async (explicitWorld) => {
  const first = mockSavedPlanForAgent();
  if (!explicitWorld) window.history.replaceState({}, "", `/plan?documentId=${first.document_id}`);
  const second = { ...first, document_id: "second-hosted-plan", title: "Second hosted Plan" };
  const third = { ...first, document_id: "third-hosted-plan", title: "Third hosted Plan" };
  const { records: [world] } = await liveApi.listWorldContainers();
  const firstSnapshot = await liveApi.getWorldOwnedPlanSnapshot(first.document_id);
  const inventory = await liveApi.listWorldOwnedPlans(world.world_id);
  vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({ ...inventory, records: [first, second, third] });
  const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
  read.mockClear();
  read.mockImplementation(async (id) => {
    if (id === second.document_id) return {
      ...firstSnapshot, record: second, markdown: "# Second hosted content\nThe watch arrives.",
    };
    if (id === third.document_id) return {
      ...firstSnapshot, record: third, markdown: "# Third hosted content\nThe guard returns.",
    };
    return firstSnapshot;
  });
  vi.spyOn(liveApi, "getHostedWorldContainer").mockResolvedValue(world);
  vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
    status: "authenticated", subject: "plan-history-test", displayName: null,
  });

  function AdmittedPlan() {
    const admission = useSelectedWorldAdmission();
    return admission.kind === "managed" ? <AgentEnabledPlanPage /> : null;
  }
  function HistoryHost() {
    const location = useSyncExternalStore(subscribeAppLocation, getAppLocationSnapshot);
    return <SelectedWorldProvider locationSnapshot={location}><AdmittedPlan /></SelectedWorldProvider>;
  }
  render(<HistoryHost />);

  await screen.findByText("The keeper waits beneath the black arch.");
  if (explicitWorld) {
    act(() => navigatePrimaryAppHref(`/adventure?world=${world.world_id}&documentId=${first.document_id}`));
    expect(read).toHaveBeenCalledExactlyOnceWith(first.document_id);
  }
  await chooseAdventure(second.document_id);
  await screen.findByText("The watch arrives.");
  await waitFor(() => expect(planImageHostCapture.props.readWorkingTarget()?.localId).toBe(second.document_id));
  if (explicitWorld) {
    await chooseAdventure(third.document_id);
    await screen.findByText("The guard returns.");
    await waitFor(() => expect(planImageHostCapture.props.readWorkingTarget()?.localId).toBe(third.document_id));
    fireEvent.click(await screen.findByRole("button", { name: "Compose layout" }));
    const insertRow = await screen.findByRole("button", { name: "Two-column row" });
    await waitFor(() => expect(insertRow).toBeEnabled());
    fireEvent.click(insertRow);
    const surface = screen.getByTestId("world-owned-plan-markdown-editor");
    const editor = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: Editor }).editor;
    act(() => window.history.go(-3));
    await screen.findByText("Save or resolve this Plan’s layout draft before opening another Plan.");
    await waitFor(() => expect(new URLSearchParams(window.location.search).get("documentId")).toBe(third.document_id));
    expect(surface.querySelectorAll("[data-page-row]")).toHaveLength(1);
    expect(read).toHaveBeenCalledTimes(3);
    act(() => { editor.commands.undo(); });
  }
  act(() => window.history.go(explicitWorld ? -3 : -1));
  await screen.findByText("The keeper waits beneath the black arch.");
  expect(screen.queryByText("The watch arrives.")).not.toBeInTheDocument();
  act(() => window.history.go(explicitWorld ? 2 : 1));
  await screen.findByText("The watch arrives.");
  await waitFor(() => expect(planImageHostCapture.props.readWorkingTarget()?.localId).toBe(second.document_id));
  expect(screen.queryByText("The keeper waits beneath the black arch.")).not.toBeInTheDocument();
  expect(read.mock.calls.map(([id]) => id)).toEqual([
    first.document_id, second.document_id, ...(explicitWorld ? [third.document_id] : []),
    first.document_id, second.document_id,
  ]);
  fireEvent.click(screen.getByRole("button", { name: "New Adventure", exact: true }));
  await waitFor(() => expect(screen.queryByText("The watch arrives.")).not.toBeInTheDocument());
  fireEvent.change(await screen.findByLabelText("Adventure title"), { target: { value: "Unsaved history draft" } });
  const draftSurface = screen.getByTestId("world-owned-plan-markdown-editor");
  const draftEditor = (draftSurface.querySelector(".ProseMirror") as HTMLElement & { editor: Editor }).editor;
  const opening = planImageHostCapture.props.readWorkingTarget.prepare("opening");
  act(() => { expect(opening("Notes for the next game.")).toBe(true); });
  expect(draftEditor.state.doc.lastChild?.textContent).toBe("Notes for the next game.");
  act(() => { draftEditor.commands.undo(); });
  expect(draftEditor.state.doc.lastChild?.textContent).toBe("");
  expect(screen.getByRole("button", { name: "Import outline" })).toBeVisible();
  act(() => { draftEditor.commands.redo(); });
  expect(draftEditor.state.doc.lastChild?.textContent).toBe("Notes for the next game.");
  const readBlank = planImageHostCapture.props.readWorkingTarget;
  expect(readBlank()).toMatchObject({documentId:null,state:"populated"});
  act(() => window.history.back());
  await screen.findByText("The watch arrives.");
  await waitFor(() => expect(planImageHostCapture.props.readWorkingTarget()?.localId).toBe(second.document_id));
  expect(read).toHaveBeenCalledTimes(explicitWorld ? 6 : 5);
  expect(read).toHaveBeenLastCalledWith(second.document_id);
  expect(readBlank()).toBeNull();
  act(() => window.history.forward());
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue("Unsaved history draft"));
  await within(await screen.findByRole("region", { name: "Focused card" })).findByText("Notes for the next game.");
  expect(screen.queryByText("The watch arrives.")).not.toBeInTheDocument();
  expect(read).toHaveBeenCalledTimes(explicitWorld ? 6 : 5);
  // Keep exercising browser history with a local draft. Explicit switches now save it first.
  act(() => window.history.back());
  await screen.findByText("The watch arrives.");
  await waitFor(() => expect(planImageHostCapture.props.readWorkingTarget()?.localId).toBe(second.document_id));
  const historyKey = worldPlanLocalDraftKey(world.world_id, "account:plan-history-test");
  const displaced = { ...JSON.parse(readSelectedPlanDraft(historyKey)!), document_id: "pre-split",
    clean: false, pending_write: { phase: "prepare", base_revision: 1, base_markdown: "old", markdown: "keep", edit_generation: 1 } };
  localStorage.setItem(historyKey, JSON.stringify(displaced));
  act(() => window.history.forward());
  await within(await screen.findByRole("region", { name: "Focused card" })).findByText("Notes for the next game.");
  expect(JSON.parse(localStorage.getItem(planDocumentDraftKey(historyKey, displaced.document_id))!))
    .toMatchObject({ pending_write: displaced.pending_write });
  expect(read).toHaveBeenCalledTimes(explicitWorld ? 7 : 6);
  if (explicitWorld) {
    const key = worldPlanLocalDraftKey(world.world_id, "account:plan-history-test");
    const current = JSON.parse(readSelectedPlanDraft(key)!);
    localStorage.setItem(key, JSON.stringify({
      ...current, local_draft_id: `local-plan:${world.world_id}:other-tab`,
      title: "Other tab draft", markdown: "Other tab notes.", create_uncertain: true,
      uncertain_create_draft: { title: "Other tab recovery", markdown: "Other tab recovery notes.", edit_generation: 1 },
    }));
    const editorSurface = screen.getByTestId("world-owned-plan-markdown-editor");
    const editor = (editorSurface.querySelector(".ProseMirror") as HTMLElement & { editor: Editor }).editor;
    act(() => { editor.commands.insertContent(" More notes."); });
    expect(JSON.parse(readSelectedPlanDraft(key)!).local_draft_id).toBe(current.local_draft_id);
    expect(JSON.parse(readSelectedPlanDraft(key)!).uncertain_create_draft).toBeNull();
    localStorage.setItem(key, JSON.stringify({
      ...current, local_draft_id: `local-plan:${world.world_id}:other-tab`,
      title: "Other tab draft", markdown: "Other tab notes.",
    }));
    const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockResolvedValue({
      ...first, revision:1, content_status:"draft", document_id: "newly-promoted-draft", title: "Unsaved history draft",
    });
    const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Stop after verifying promotion input"));
    fireEvent.click(screen.getByRole("button", { name: "Save Adventure", exact: true }));
    await waitFor(() => expect(prepare).toHaveBeenCalled());
    expect(create).toHaveBeenCalledWith(expect.objectContaining({ title: "Unsaved history draft" }));
    expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ markdown: expect.stringContaining("More notes.") }));
    expect(new URLSearchParams(window.location.search).get("documentId")).toBe("newly-promoted-draft");
    expect(window.history.state.prepDraft).toBeUndefined();
  }
});

it("protects a literal Plan title from replacement on an otherwise empty Adventure", async () => {
  mockSavedPlanForAgent();
  const { records: [world] } = await liveApi.listWorldContainers();
  vi.spyOn(liveApi, "getHostedWorldContainer").mockResolvedValue(world);
  vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
    status: "authenticated", subject: "title-owner", displayName: null,
  });
  window.history.replaceState({}, "", `/adventure?world=${world.world_id}`);
  render(<SelectedWorldProvider locationSnapshot={getAppLocationSnapshot()}><AgentEnabledPlanPage /></SelectedWorldProvider>);
  const title = await screen.findByLabelText("Adventure title");
  await waitFor(() => expect(planImageHostCapture.props.readWorkingTarget()?.state).toBe("empty"));
  expect(liveApi.getManagedWorldPlanContext).toHaveBeenCalledExactlyOnceWith(world.world_id, expect.any(AbortSignal));
  const apply = planImageHostCapture.props.readWorkingTarget.prepare("title");
  expect(apply).toBeTypeOf("function");
  fireEvent.change(title, {target: {value: "Plan"}});
  expect(planImageHostCapture.props.readWorkingTarget()?.state).toBe("populated");
  expect(planImageHostCapture.props.readWorkingTarget.prepare("title")).toBeUndefined();
  expect(apply("Another title")).toBe(false);
  expect(title).toHaveValue("Plan");
});

it("keeps another signed-in account's blank Plan recovery out of the current draft", async () => {
  mockSavedPlanForAgent();
  const { records: [world] } = await liveApi.listWorldContainers();
  vi.spyOn(liveApi, "getHostedWorldContainer").mockResolvedValue(world);
  const auth = vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
    status: "authenticated", subject: "current-account", displayName: null,
  });
  const foreignKey = worldPlanLocalDraftKey(world.world_id, "account:different-account");
  const foreign = JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: world.world_id,
    document_id: null, local_draft_id: `local-plan:${world.world_id}:foreign`, history_scope: "account:different-account",
    title: "Foreign title", markdown: "Foreign body", revision: null, create_uncertain: true,
    uncertain_create_draft: { title: "Foreign recovery", markdown: "Foreign recovery body", edit_generation: 1 },
  });
  localStorage.setItem(foreignKey, foreign);
  localStorage.setItem(worldPlanLocalDraftKey(world.world_id), foreign);
  window.history.replaceState({}, "", `/plan?world=${world.world_id}`);
  const tree = <SelectedWorldProvider locationSnapshot={getAppLocationSnapshot()}><AgentEnabledPlanPage /></SelectedWorldProvider>;
  const current = render(tree);
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue(""));
  expect(JSON.parse(localStorage.getItem(worldPlanLocalDraftKey(world.world_id, "account:current-account"))!)).toMatchObject({
    history_scope: "account:current-account", title: "", uncertain_create_draft: null,
  });
  expect(localStorage.getItem(foreignKey)).toBe(foreign);
  current.unmount();
  auth.mockReturnValue({ status: "authenticated", subject: "different-account", displayName: null });
  vi.spyOn(liveApi, "getHostedWorldContainer").mockResolvedValue(world);
  render(tree);
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue("Foreign title"));
});

function savedWorldPlanConversation() {
  const region = screen.getByRole("region", { name: "World conversation" });
  const options = screen.getByTitle("Conversation options");
  if (!(options.closest("details") as HTMLDetailsElement).open) fireEvent.click(options);
  const context = screen.getByRole("button", { name: /^(Show|Hide) context$/ });
  if (context.getAttribute("aria-expanded") !== "true") fireEvent.click(context);
  return region;
}

function messageDungeonBuddyField(conversation = savedWorldPlanConversation()) {
  return within(conversation).getByLabelText("Message DungeonBuddy");
}

function sendDiscussMessage(conversation = savedWorldPlanConversation()) {
  const discussIntent = within(conversation).queryByRole("radio", { name: "Discuss" });
  if (discussIntent) expect(discussIntent).toBeChecked();
  fireEvent.click(within(conversation).getByRole("button", { name: "Send message" }));
}

function openAdvancedDetails(conversation = savedWorldPlanConversation()) {
  const more = screen.getByTitle("Conversation options").closest("details");
  if (more && !more.open) fireEvent.click(more.querySelector("summary")!);
  fireEvent.click(within(conversation).getByText("Advanced details"));
}

const savedAgentPlanId = "saved-plan-agent-test";
const savedAgentPlanText = "# Private Plan prose\nThe keeper waits beneath the black arch.\n";
const twoScenePlanMarkdown = [
  "# Saved Plan",
  "<!-- dmb-playable-element:v2 kind=beat id=beat:road beat_kind=spine -->",
  "## Road",
  "",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->",
  "### Arrival",
  "The keeper waits beneath the black arch.",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:warehouse -->",
  "### Warehouse",
  "A lantern moves behind the loading door.",
].join("\n") + "\n";

it("displays legacy placeholder titles as cards without rewriting the saved draft", async () => {
  const source = twoScenePlanMarkdown.replace("## Road", "## Untitled beat")
    .replace("### Arrival", "### Untitled scene 2");
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, source);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  window.history.replaceState({}, "", location);
  render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  const paper = await screen.findByRole("region", {name:"Focused card"});
  expect(screen.getByRole("button", {name:"Toggle parent card: Untitled parent card"})).toBeVisible();
  const thumbnail = screen.getByRole("button", {name:"Show card: Untitled card 2"});
  expect(within(thumbnail).getAllByText("Untitled card 2")).toHaveLength(1);
  fireEvent.click(within(paper).getByRole("button", {name:"Untitled card 2"}));
  fireEvent.keyDown(screen.getByRole("textbox", {name:"Card title"}), {key:"Escape"});
  const dom = paper.querySelector(".ProseMirror") as HTMLElement & {editor: Editor};
  expect(dom.editor.getText()).toContain("Untitled scene 2");
  expect(dom.editor.getText()).toContain("Untitled beat");
});

it("confirms card deletion from both menus and autosaves only surviving cards", async () => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  window.history.replaceState({}, "", location);
  const save = vi.spyOn(liveApi, "savePlanEditor").mockRejectedValue(new Error("Stop at writer"));
  render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  const paper = await screen.findByRole("region", {name:"Focused card"});
  const dom = paper.querySelector(".ProseMirror") as HTMLElement & {editor: Editor};
  vi.spyOn(dom.editor.view, "posAtCoords").mockImplementation(() => ({pos: dom.editor.state.selection.from, inside: 0}));
  dom.editor.view.setProps({handleScrollToSelection: () => true});
  const remove = (target: HTMLElement) => {
    fireEvent.contextMenu(target);
    fireEvent.click(screen.getByRole("menuitem", {name:"Delete Card"}));
    return screen.getByRole("dialog", {name:"Delete card"});
  };
  const dialog = remove(screen.getByRole("button", {name:"Show card: Warehouse"}));
  expect(dialog).toHaveTextContent("Warehouse");
  fireEvent.click(within(dialog).getByRole("button", {name:"Cancel"}));
  expect(screen.getAllByRole("button", {name:/^Show card:/})).toHaveLength(2);
  const confirm = remove(dom);
  expect(confirm).toHaveTextContent("Arrival");
  fireEvent.click(within(confirm).getByRole("button", {name:"Delete card"}));
  expect(screen.getByRole("button", {name:"Show card: Warehouse"})).toHaveAttribute("aria-current", "true");
  expect(screen.queryByRole("button", {name:"Show card: Arrival"})).toBeNull();
  act(() => { dom.editor.commands.undo(); });
  expect(screen.getAllByRole("button", {name:/^Show card:/})).toHaveLength(2);
  act(() => { dom.editor.commands.redo(); });
  await waitFor(() => expect(save).toHaveBeenCalledOnce(), {timeout:2500});
  const markdown = save.mock.calls[0]![0].markdown;
  expect(markdown).not.toContain("scene:arrival");
  expect(markdown).toContain("A lantern moves behind the loading door.");
});

it("writes on blank paper after Read Aloud and before the next card", async () => {
  const source = twoScenePlanMarkdown.replace("The keeper waits beneath the black arch.",
    "\n> [!READ-ALOUD]\n> The keeper waits.\n");
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, source);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  window.history.replaceState({}, "", location);
  const save = vi.spyOn(liveApi, "savePlanEditor").mockRejectedValue(new Error("Stop at writer"));
  render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  const paper = await screen.findByRole("region", {name:"Focused card"});
  const canvas = within(paper).getByTestId("world-owned-plan-editor");
  const dom = paper.querySelector(".ProseMirror") as HTMLElement & {editor: Editor};
  const editor = dom.editor;
  const callout = dom.querySelector("[data-md-callout]")!;
  vi.spyOn(callout, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 100, 300, 100));
  const original = editor.state.doc;
  const update = vi.fn();
  editor.on("update", update);
  vi.spyOn(editor.view, "posAtCoords").mockReturnValue(null);
  fireEvent.mouseDown(dom, {clientY:150});
  fireEvent.mouseDown(callout, {clientY:160});
  fireEvent.mouseDown(dom, {clientY:250, button:2});
  fireEvent.mouseDown(canvas, {clientY:250, shiftKey:true});
  expect(editor.state.doc).toBe(original);
  fireEvent.mouseDown(canvas, {clientY:250});
  const first = editor.state.doc;
  expect(first.childCount).toBe(original.childCount + 1);
  fireEvent.mouseDown(dom, {clientY:250});
  expect(editor.state.doc).toBe(first);
  expect(update).not.toHaveBeenCalled();
  expect(editor.state.selection.$from.depth).toBe(1);
  expect(editor.state.selection.$from.parent.type.name).toBe("paragraph");
  act(() => { editor.commands.insertContent("Behind the screen."); });
  await waitFor(() => expect(save).toHaveBeenCalledOnce(), {timeout:2500});
  const markdown = save.mock.calls[0]![0].markdown;
  expect(markdown).toContain("> The keeper waits.\n\nBehind the screen.\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:warehouse -->");
  expect(markdown.endsWith(source.slice(source.indexOf("### Warehouse")))).toBe(true);
});

const currentTwoScenePlanMarkdown = `# Saved Plan

<!-- dmb-playable-element:v2 kind=beat id=beat:road beat_kind=spine -->
## Road
<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->
### Arrival
The keeper waits beneath the black arch.
<!-- dmb-playable-element:v2 kind=scene id=scene:warehouse -->
### Warehouse
A lantern moves behind the loading door.
`;

it.each([false,true] as const)("captures the current Ask scene without Select for Edit; editor selection precedence=%s", async (selectText) => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown.replace("### Arrival", "### Quiet test scene"));
  const prepareSave = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Explicit Save test stop"));
  const commitSave = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite");
  let reject!:(error:Error)=>void;
  const pending=new Promise<never>((_resolve,fail)=>{reject=fail;});
  const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockReturnValue(pending);
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>);
  const page = await screen.findByTestId("world-owned-plan");
  await openPlanConversation();
  expect(await screen.findByRole("region", { name: "Plan content" })).toBeInTheDocument();
  const reader = await screen.findByRole("region", { name: "Focused card" });
  expect(within(reader).queryByRole("button", { name: "Select for Edit" })).not.toBeInTheDocument();
  const conversation = savedWorldPlanConversation();
  expect(within(conversation).getByRole("group", { name: "Selected change target" })).toHaveTextContent("Target: Quiet test scene");
  if (selectText === true) {
    const editor = (screen.getByTestId("world-owned-plan-markdown-editor").querySelector(".ProseMirror") as any).editor;
    let keeper = -1;
    editor.state.doc.descendants((node: any, pos: number) => { if (node.isText && node.text?.startsWith("The keeper")) keeper = pos + 4; });
    expect(keeper).toBeGreaterThan(0);
    act(() => editor.commands.setTextSelection({ from: keeper, to: keeper + 6 }));
    expect(within(conversation).getByLabelText("Actual Plan change target")).toHaveTextContent("Replace selected editor text");
  }
  fireEvent.change(messageDungeonBuddyField(conversation), { target: { value: "For this disposable synthetic Plan only, propose appending exactly this line to the selected Quiet test scene body: Optional GM cue: Ask each player what they notice first. Preserve all existing text and playable markers; make no other change." } });
  fireEvent.click(within(conversation).getByRole("button", { name: "Request a Plan change" }));
  fireEvent.click(within(conversation).getByRole("button", { name: "Propose edit" }));
  await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
  const request=post.mock.calls[0]![0],capture=request.plan_authoring_capture!;
  expect(request.plan_requested_operation).toBe('write_current_page');
  expect(capture).toMatchObject({base_revision:7,base_content_sha256:'b'.repeat(64)});
  expect(capture.draft_sha256).toMatch(/^[a-f0-9]{64}$/);
  if(selectText){
    expect(capture.target_kind).toBe('replace_selection');expect(capture.playable_target).toBeNull();expect(capture.selected_text).toBe('keeper');
  }else{
    expect(capture.target_kind).toBe('replace_playable_body');
    expect(capture.playable_target).toMatchObject({kind:'scene',id:'scene:arrival',body_markdown:'The keeper waits beneath the black arch.\n'});
    expect(capture.playable_target?.body_sha256).toBe(createHash('sha256').update(capture.playable_target!.body_markdown).digest('hex'));
  }
  expect(request.plan_placement_catalog?.entries.length).toBeGreaterThan(0);
  expect(prepareSave).not.toHaveBeenCalled();expect(commitSave).not.toHaveBeenCalled();
  expect(screen.getByTestId('world-owned-plan-markdown-editor')).not.toHaveTextContent('Optional GM cue:');
  expect(page).toHaveTextContent('A lantern moves behind the loading door.');
  await act(async()=>reject(new Error('Synthetic unknown native response')));
});

function planAgentNamespace(documentId = savedAgentPlanId) {
  return `world-plan-agent:world:${encodeURIComponent(worldId)}:document:${encodeURIComponent(documentId)}`;
}

it("does not send a scene proposal when the mounted snapshot has a stale committed basis", async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 8, twoScenePlanMarkdown);
  const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>);
  const page = await screen.findByTestId("world-owned-plan");
  await openPlanConversation();
  await screen.findByRole("region", { name: "Focused card" });
  const conversation = savedWorldPlanConversation();
  fireEvent.change(messageDungeonBuddyField(conversation), { target: { value: "Append a cue to the current scene." } });
  fireEvent.click(within(conversation).getByRole("button", { name: "Request a Plan change" }));
  fireEvent.click(within(conversation).getByRole("button", { name: "Propose edit" }));
  await waitFor(() => expect(within(conversation).getByRole("alert")).toHaveTextContent(/Select the scene|stale|changed/));
  expect(post).not.toHaveBeenCalled();
  expect(within(conversation).queryByRole("region", { name: "Review proposed Plan edit" })).not.toBeInTheDocument();
});

function mockSavedPlanForAgent(
  documentId = savedAgentPlanId,
  revision = 7,
  committedObjectRevision = revision,
  markdown = savedAgentPlanText,
  ownerWorldId = worldId,
) {
  window.history.replaceState({}, "", `/plan?world=${ownerWorldId}&documentId=${documentId}`);
  const record = worldPlanRecord(documentId, ownerWorldId, revision);
  record.title = "Of Conks Session Plan";
  record.target_relpath = `out/workspace/plan/${documentId}.md`;
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockResolvedValue(record);
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(ownerWorldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{
      schema_version: "dmb_world_container_record_v1",
      world_id: ownerWorldId,
      name: "Of Conks",
      source_root_relpath: "corpus/of-conks-cons-demo-markdown",
      created_at: "2026-01-01T00:00:00Z",
    }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: ownerWorldId,
    records: [record],
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record,
    markdown,
    content_sha256: "b".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: revision,
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanCommittedRevision").mockResolvedValue({
    schema_version: "dmb_workspace_committed_revision_v2",
    scope_mode: "world",
    world_id: ownerWorldId,
    campaign_id: null,
    document_id: documentId,
    kind: "plan",
    title: "Of Conks Session Plan",
    status: "active",
    object_revision: committedObjectRevision,
    work_revision_id: "00000000-0000-4000-8000-000000000004",
    revision_n: 4,
    markdown,
    content_sha256: "b".repeat(64),
    has_divergent_working_copy: true,
    target_relpath: record.target_relpath,
  } satisfies WorldOwnedCommittedRevisionV2);
  return record;
}

const graphActivationMarkdown = [
  "# Saved Plan",
  "",
  "<!-- dmb-playable-element:v2 kind=beat id=beat:road beat_kind=spine -->",
  "## Road",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->",
  "### Arrival",
  "Read [Ironveil Warehouse](dmb-node:loc:ironveil-warehouse) before entering.",
].join("\n") + "\n";

function nativeGraphActivationFixture() {
 const scope={managed_world_id:'elderwyld',native_world_id:'eldyrwild',binding_version:3,revision_id:'native-head-3',scope_mode:'world' as const,campaign_id:null};
 const record:import('../api/nativeGraphInspection').NativeAssertion={assertion_id:'a:s25',subject_entity_id:'loc:ironveil-warehouse',predicate:'dnd5e:name',value:{kind:'literal',value:'Ironveil Warehouse'},metadata:{scope:[],visibility:{kind:'public'},epistemic_basis:'speculative',claim_mode:'dungeonbuddy.claim:belief',standing:'provisional',evidence_ref_ids:['ev:s25'],temporal_scope:{kind:'unknown'},domain_metadata:[]}};
 const catalog:import('../api/nativeGraphInspection').NativeGraphObjectIndex={schema:'dmb_native_graph_objects_v1',scope,identity:{space_id:'eldyrwild',revision_id:'native-head-3'},objects:[{id:record.subject_entity_id,names:['Ironveil Warehouse']}],connections:0,completeness:{status:'complete',reason:null}};
 const detail:import('../api/nativeGraphInspection').NativeGraphEntity={schema:'dmb_native_graph_entity_v1',scope,entity:{found:true,assertions:[record],evidence:[{evidence_ref_id:'ev:s25',evidence_role:'support'}],completeness:{status:'complete',reason:null}}};
 return {scope,catalog,detail};
}

function canonicalFixtureJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonicalFixtureJson).join(",")}]`;
  if (value !== null && typeof value === "object") {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record).sort().map((key) => `${JSON.stringify(key)}:${canonicalFixtureJson(record[key])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

function historyCorrelationKey(request: WorldPlanAgentTurnRequestV1): string {
  const hash = createHash("sha1").update(Buffer.from("6ba7b8119dad11d180b400c04fd430c8", "hex"))
    .update(`dmb-agent-turn:${request.owner_scope.world_id}:${request.turn_id}`).digest();
  hash[6] = (hash[6]! & 0x0f) | 0x50;
  hash[8] = (hash[8]! & 0x3f) | 0x80;
  const hex = hash.subarray(0, 16).toString("hex");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function planGraphContext(
  status: WorldPlanGraphAnswerContextStatusV1,
  options: {
    request?: WorldPlanAgentTurnRequestV1;
    execution?: WorldPlanGraphExecutionProjectionV1 | null;
    completion?: boolean;
  } = {},
): WorldPlanAgentPlanContextV2 {
  const worldId = options.request!.owner_scope.world_id;
  const documentId = options.request!.primary_work.object_id;
  const workRevisionId = "00000000-0000-4000-8000-000000000004";
  const contentSha256 = options.request!.primary_work.expected_content_sha256;
  const graphClaimed = status === "graph_grounded" || status === "graph_grounded_partial";
  const sufficient = status !== "plan_only_insufficient_evidence";
  const graphRevision = "graph-revision-test";
  const assertionIds = sufficient ? ["assertion-internal-test"] : [];
  const evidenceIds = sufficient ? ["evidence-internal-test"] : [];
  const receiptPayload = {
    schema: "dmb_agent_plan_world_graph_context_receipt_v1" as const,
    receipt_serializer_version: "canonical-json-utf8-v1" as const,
    context_receipt_sha256: "0".repeat(64),
    plan_context_policy: options.request?.plan_context_policy ?? { schema: "dmb_plan_context_policy_v1" as const, policy: "auto_plan_world" as const },
    plan_basis: {
      world_id: worldId,
      document_id: documentId,
      object_revision: options.request?.primary_work.expected_revision ?? 7,
      work_revision_id: workRevisionId,
      revision_n: options.request?.primary_work.expected_revision_n ?? 1,
      content_sha256: options.request?.primary_work.expected_content_sha256 ?? contentSha256,
    },
    playable_target: options.request?.playable_target ? {
      schema: "dmb_plan_playable_target_receipt_v1" as const,
      kind: options.request.playable_target.kind,
      id: options.request.playable_target.id,
      marker_grammar_version: "v2" as const,
    } : null,
    graph_authority: {
      managed_world_id: worldId,
      native_world_id: "native-world-internal-test",
      binding_version: 3,
      scope_mode: "world" as const,
      campaign_id: null,
      admissibility_version: "admissibility-test-v1",
      graph_revision: graphRevision,
    },
    graph_packet: {
      schema: "dmb_plan_world_graph_packet_v1" as const,
      packet_serializer_version: "canonical-json-utf8-v1" as const,
      selection_policy_version: "selection-test-v1",
      evidence_sufficiency_policy_version: "evidence-test-v1",
      retrieval_packet_sha256: "b".repeat(64),
      candidate_assertion_ids: assertionIds,
      candidate_relationship_ids: [],
      candidate_evidence_ref_ids: evidenceIds,
      retrieval_status: sufficient ? "complete" as const : "empty" as const,
      evidence_sufficiency_status: sufficient ? "sufficient" as const : "insufficient" as const,
      result_limit: 10,
      coverage_status: status === "graph_grounded_partial" ? "incomplete" as const : "complete" as const,
      truncated: status === "graph_grounded_partial",
      omission_reasons: sufficient ? [] : ["no_claim_ready_evidence"],
    },
    assembled_input: {
      assembler_version: "assembler-test-v1",
      budget_policy_version: "budget-test-v1",
      provider_model_name: "test-model",
      provider_model_version: "test-model-v1",
      tokenizer_name: "test-tokenizer",
      tokenizer_version: "test-tokenizer-v1",
      provider_envelope_input_tokens: 400,
      output_token_reserve: 100,
      context_window_limit: 1000,
      packet_disposition: sufficient ? "included" as const : "omitted_insufficient" as const,
      packet_disposition_reason: sufficient ? null : "insufficient_evidence" as const,
      dispatched_packet_sha256: sufficient ? "c".repeat(64) : null,
      dispatched_assertion_ids: assertionIds,
      dispatched_relationship_ids: [],
      dispatched_evidence_ref_ids: evidenceIds,
      source_token_accounting: [{ source_kind: "plan" as const, source_id: documentId, input_tokens: 200 }],
      included_history: [],
      assembled_input_sha256: "d".repeat(64),
    },
    evidence_mode: "metadata_only" as const,
    source_opened: false as const,
  };
  const { context_receipt_sha256: _ignored, ...receiptForHash } = receiptPayload;
  const receiptDigest = createHash("sha256").update(canonicalFixtureJson(receiptForHash)).digest("hex");
  const receipt = { ...receiptPayload, context_receipt_sha256: receiptDigest };
  const segments = graphClaimed
    ? [{
      kind: "graph_claim" as const,
      claim_id: "claim-internal-test",
      text: "The western gate is watched.",
      target_kind: "assertion" as const,
      target_id: assertionIds[0]!,
      graph_revision: graphRevision,
      evidence_ref_ids: evidenceIds,
    }]
    : [{ kind: "connective" as const, text: "The keeper is below the black arch." }];
  const citationEntries = graphClaimed ? [{
    claim_id: "claim-internal-test",
    target_kind: "assertion" as const,
    target_id: assertionIds[0]!,
    graph_revision: graphRevision,
    evidence_ref_ids: evidenceIds,
    source_opened: false as const,
  }] : [];
  return {
    schema: "dmb_agent_plan_world_graph_context_response_v2",
    receipt,
    completion: options.completion === false ? null : {
      schema: "dmb_plan_world_graph_completion_v1",
      context_receipt_sha256: receiptDigest,
      answer_basis: graphClaimed ? "committed_plan_plus_world_graph" : "committed_plan",
      answer_context_status: status,
      answer_segments: segments,
      citation_map: graphClaimed ? {
        schema: "dmb_graph_citation_map_v1",
        context_receipt_sha256: receiptDigest,
        entries: citationEntries,
      } : null,
    },
    execution: options.execution === undefined ? {
      schema: "dmb_agent_plan_world_graph_execution_projection_v1",
      claimability: "completed",
      authorization_state: "response_received",
      automatic_redispatch: false,
    } : options.execution,
    delivery_replay: false,
  };
}

let serverHistoryTurns: WorldAgentConversationHistoryTurnV3[] = [];
let serverHistorySnapshot: (owner: string) => WorldAgentConversationHistoryResponse;

function worldPlanAgentResponse(request: WorldPlanAgentTurnRequestV1): WorldPlanAgentTurnResponse {
  const planContext = request.plan_context_policy ? planGraphContext("plan_only_insufficient_evidence", { request }) : null;
  serverHistoryTurns.push({
    ...(planContext ? { plan_context: planContext } : {}),
    idempotency_key: historyCorrelationKey(request),
    turn_id: request.turn_id, sequence: serverHistoryTurns.length + 1,
    lifecycle_status: "completed", user_text: request.message,
    assistant_text: "The keeper is below the black arch.",
    provenance: {
      world_id: request.owner_scope.world_id, surface_resolution: "resolved",
      surface_id: "plan", surface_instance_id: request.surface.instance_id,
      primary_work: {
        resolution: "resolved", kind: "plan", object_id: request.primary_work.object_id,
        revision: String(request.primary_work.expected_revision), content_sha256: request.primary_work.expected_content_sha256,
        object_revision: request.primary_work.expected_revision,
        work_revision_id: "00000000-0000-4000-8000-000000000004", revision_n: request.primary_work.expected_revision_n,
      },
      supporting_work: request.playable_target ? [{
        resolution: "resolved",
        kind: "dmb_plan_playable_target_v1",
        object_id: request.playable_target.id,
        revision: "v2",
        content_sha256: null,
        object_revision: null,
        work_revision_id: null,
        revision_n: null,
      }] : [],
      selected_object: {
        resolution: "absent", kind: null, object_id: null, revision: null,
        content_sha256: null, object_revision: null, work_revision_id: null, revision_n: null,
      },
    },
  });
  const response: WorldPlanAgentTurnResponse = {
    schema: "dmb_agent_turn_response_v1",
    client_thread_id: request.client_thread_id,
    turn_id: request.turn_id,
    surface: { surface_id: "plan", instance_id: request.surface.instance_id, status: "resolved" },
    owner_scope: { status: "resolved", kind: "world", owner_id: request.owner_scope.world_id, name: "Of Conks" },
    primary_work: {
      status: "resolved",
      kind: "plan",
      object_id: request.primary_work.object_id,
      revision_used: request.primary_work.expected_revision,
      expected_revision: request.primary_work.expected_revision,
      content_basis: {
        world_id: request.owner_scope.world_id,
        document_id: request.primary_work.object_id,
        object_revision: request.primary_work.expected_revision,
        work_revision_id: "00000000-0000-4000-8000-000000000004",
        revision_n: request.primary_work.expected_revision_n,
        content_sha256: request.primary_work.expected_content_sha256,
        committed_status: "committed",
        has_divergent_working_copy: true,
      },
    },
    client_work_state_reported: request.client_work_state,
    graph: {
      status: "not_requested",
      world_id: null,
      campaign_id: null,
      scope_mode: null,
      revision_id: null,
      focus: null,
      selection_node_id: null,
      selection_found: null,
      head_revision_id: null,
      is_head: null,
    },
    conversation: {
      client_thread_id: request.client_thread_id,
      turn_id: request.turn_id,
      pointer_status: "absent",
      pointer_id: null,
      conversation_id: "11111111-1111-4111-8111-111111111111",
    },
    answer: {
      status: "ok",
      text: "The keeper is below the black arch.",
      code: null,
      message: null,
      graph_grounded: false,
      trace: { raw_source: "MUST_NOT_BE_PERSISTED" },
    },
  };
  return planContext ? { ...response, schema: "dmb_agent_turn_response_v2", plan_context: planContext } : response;
}

function PublicationProbe() {
  const { surfaceInteractionBasePublication } = useAgentInteraction();
  const publication = surfaceInteractionBasePublication;
  return (
    <div data-testid="world-plan-publication"
      data-instance-key={publication?.identity.instanceKey ?? "none"}
      data-work-object={publication?.canvas?.workObject ? `${publication.canvas.workObject.kind}:${publication.canvas.workObject.id}` : "none"}
    />
  );
}

beforeAll(() => {
  Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value:function(this:HTMLDialogElement){this.setAttribute('open','');}});
  Object.defineProperty(HTMLDialogElement.prototype,'close',{configurable:true,value:function(this:HTMLDialogElement){this.removeAttribute('open');}});
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: webcrypto });
});

beforeEach(() => {
  vi.spyOn(liveApi, "getAdventureResumeId").mockResolvedValue(null);
  serverHistoryTurns = [];
  vi.spyOn(liveApi,"getWorldPlanConversationActions").mockImplementation(async(world,conversation)=>({schema_version:"dmb_world_plan_action_conversation_projection_v1",world_id:world,conversation_id:conversation,actions:[],next_before_action_sequence:null} as any));
  serverHistorySnapshot = owner => ({
    schema: "dmb_agent_conversation_history_v3",
    world_id: owner,
    conversation_state: "active",
    conversation_id: "11111111-1111-4111-8111-111111111111",
    active_conversation_id: "11111111-1111-4111-8111-111111111111",
    pointer_revision: 1,
    turns: [...serverHistoryTurns],
    next_before_sequence: null,
  });
  vi.spyOn(liveApi, "getWorldAgentConversationHistory").mockImplementation(async (owner, options = {}) => {
    const page = serverHistorySnapshot(owner);
    return {...page, turns: options.limit === 1 ? page.turns.filter(turn => turn.sequence === options.beforeSequence! - 1) : page.turns} as WorldAgentConversationHistoryResponse;
  });
  vi.spyOn(conversationLibraryApi, 'readActiveConversationMessages').mockImplementation(async (owner, before) => {
    const page = serverHistorySnapshot(owner);
    return {schema: 'dmb_active_conversation_messages_v4', world_id: owner, conversation_state: page.conversation_state,
      conversation_id: page.conversation_id, active_conversation_id: page.active_conversation_id, pointer_revision: page.pointer_revision,
      next_before_sequence: null, messages: page.turns.filter(turn => before === undefined || turn.sequence < before).map(turn => ({
        turn_id: turn.turn_id, sequence: turn.sequence, status: turn.lifecycle_status, user_text: turn.user_text,
        assistant_text: turn.assistant_text, citation_preview: null, reply_object: null, authored_references: null, revision: 1, idempotency_key: 'idempotency_key' in turn ? turn.idempotency_key : '', provenance: turn.provenance,
      }))};
  });
  vi.spyOn(liveApi, "getWorldPlanDocumentEditActions").mockImplementation(async (owner, documentId) => {
    const committed = { object_revision: 7, work_revision_id: "00000000-0000-4000-8000-000000000004", revision_n: 4, content_sha256: "b".repeat(64) };
    return {
      schema_version: "dmb_world_plan_action_projection_v1",
      basis: {
        world_id: owner,
        document_id: documentId,
        object_revision: committed.object_revision,
        work_revision_id: committed.work_revision_id,
        revision_n: committed.revision_n,
        content_sha256: committed.content_sha256,
      },
      actions: [],
    };
  });
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  liveApi.setNativeGraphAccessToken(null);
  vi.restoreAllMocks();
  localStorage.clear();
  sessionStorage.clear();
  window.history.replaceState({}, "", "/");
  chromeCapture.editorTools = null;
});

it("opens exact native World objects and source passages from the card without changing Plan or conversation", async () => {
 const owner='elderwyld';
 const record=mockSavedPlanForAgent('saved-plan-graph-activation',7,7,graphActivationMarkdown,owner);
 const {scope,catalog,detail}=nativeGraphActivationFixture();
 vi.spyOn(liveApi,'inspectCurrentWorldEntity').mockResolvedValue({...detail,entity:{...detail.entity,identity:{...catalog.identity,entity_id:'loc:ironveil-warehouse'}}});
 const projection=vi.spyOn(liveApi,'postManagedWorldGraphProjection');
 const legacy=vi.spyOn(liveApi,'postWorldGraphCompleteObject');
 const lookup=vi.spyOn(liveApi,'getNativeGraphObjects').mockResolvedValue(catalog);
 vi.spyOn(liveApi,'listWorldMechanicsAssociations').mockResolvedValue([]);
 const read=vi.spyOn(liveApi,'inspectNativeGraph').mockImplementation(async(_pin,selection)=>selection.kind==='entity'?detail:{schema:'dmb_native_graph_source_v1',scope,source:{status:'available',text:'Lysandra led the warehouse watch through the storm.',source_artifact_id:'artifact:s25',source_revision_id:'srev',body_sha256:'body',span_sha256:'span',span_start_byte:0,span_end_byte:49,source_authority_epoch:3}});
 const save=vi.spyOn(liveApi,'commitWorldOwnedPlanMarkdownWrite');const prepare=vi.spyOn(liveApi,'prepareTiptapMarkdownWrite');
 render(<SelectedWorldProvider locationSnapshot={`/plan?world=${owner}&documentId=${record.document_id}`}><GraphEnabledAgentPlanPage owner={owner}/></SelectedWorldProvider>);
 await screen.findByTestId('world-owned-plan');fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
 const originalReference=await screen.findByRole('button',{name:'Ironveil Warehouse'});
 const editorDom=screen.getByTestId('world-owned-plan-markdown-editor').querySelector('.ProseMirror') as HTMLElement&{editor:import('@tiptap/core').Editor};
 const content=editorDom.editor.getJSON();const conversation=screen.getByRole('region',{name:'World conversation'});const conversationText=conversation.textContent;
 expect(lookup).not.toHaveBeenCalled();expect(projection).not.toHaveBeenCalled();
 act(()=>originalReference.focus());fireEvent.click(originalReference);
 const inspector=await screen.findByRole('dialog',{name:'Object · Ironveil Warehouse'});
 expect(inspector).toHaveClass('native-graph-object-preview');expect(inspector).not.toContainElement(conversation);
 fireEvent.click(await within(inspector).findByRole('button',{name:'Read supporting source'}));
 expect(await within(inspector).findByText('Lysandra led the warehouse watch through the storm.')).toBeInTheDocument();
 expect(read).toHaveBeenLastCalledWith(scope,{kind:'source',assertion_id:'a:s25',evidence_ref_id:'ev:s25'});
 fireEvent.click(within(inspector).getByRole('button',{name:'Close passage'}));
 fireEvent.click(within(inspector).getByRole('button',{name:'Close object preview'}));await waitFor(()=>expect(originalReference).toHaveFocus());
 expect(screen.getByRole('region',{name:'World conversation'})).toBe(conversation);expect(conversation.textContent).toBe(conversationText);
 expect(editorDom.isConnected).toBe(true);expect(editorDom.editor.getJSON()).toEqual(content);expect(projection).not.toHaveBeenCalled();expect(legacy).not.toHaveBeenCalled();expect(save).not.toHaveBeenCalled();expect(prepare).not.toHaveBeenCalled();
});

it("adds a World reference from the scene sidebar without moving the Plan editor", async () => {
  const owner = "elderwyld";
  const record = mockSavedPlanForAgent("saved-plan-context-sidebar", 7, 7, graphActivationMarkdown, owner);
  const location = `/plan?world=${owner}&documentId=${record.document_id}&view=cards`;
  window.history.replaceState({}, "", location);
  const { catalog } = nativeGraphActivationFixture();
  const lookup = vi.spyOn(liveApi, "getNativeGraphObjects").mockResolvedValue(catalog);
  vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Fixture stops at Plan writer"));
  render(<SelectedWorldProvider locationSnapshot={location}><GraphEnabledAgentPlanPage owner={owner} /></SelectedWorldProvider>);
  const card = await screen.findByRole("region", { name: "Focused card" });
  const context = within(card).getByRole("complementary", { name: "Card context" });
  const editor = within(card).getByTestId("world-owned-plan-markdown-editor");
  expect(context.closest(".has-scene-context")).toContainElement(editor);
  const tools = within(context);
  const add = tools.getByRole("button", { name: "Add World reference" });
  expect(add).toHaveAttribute("aria-expanded", "false");
  expect(tools.queryByRole("searchbox")).not.toBeInTheDocument();
  expect(lookup).not.toHaveBeenCalled();
  fireEvent.click(add);
  const search = tools.getByRole("searchbox", { name: "Find an object" });
  expect(search).toBeVisible();
  expect(search).toHaveFocus();
  fireEvent.change(search, { target: { value: "Ironveil" } });
  fireEvent.change(tools.getByLabelText("Show under"), { target: { value: "Location" } });
  fireEvent.click(await tools.findByRole("button", { name: "Add Ironveil Warehouse", exact: true }));
  expect(tools.getByRole("button", { name: "Open Ironveil Warehouse in the World viewer" })).toBeInTheDocument();
  expect(add).toHaveFocus();
  expect(tools.queryByRole("searchbox")).not.toBeInTheDocument();
  expect(lookup).toHaveBeenCalledTimes(1);
  expect(tools.queryByRole("button", { name: "Refresh reviewed Graph" })).not.toBeInTheDocument();
  expect(within(card).getByTestId("world-owned-plan-markdown-editor")).toBe(editor);
});

it("keeps Plan context available across cards and removes it without changing their text", async () => {
  const owner = "elderwyld";
  const markdown = graphActivationMarkdown + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:yard -->\n### Yard\n\nThe yard is empty.\n";
  const record = mockSavedPlanForAgent("saved-plan-wide-context", 7, 7, markdown, owner);
  const location = `/plan?world=${owner}&documentId=${record.document_id}&view=cards`;
  window.history.replaceState({}, "", location);
  vi.spyOn(liveApi, "getNativeGraphObjects").mockResolvedValue(nativeGraphActivationFixture().catalog);
  render(<SelectedWorldProvider locationSnapshot={location}><GraphEnabledAgentPlanPage owner={owner} /></SelectedWorldProvider>);
  const panel = await screen.findByRole("complementary", { name: "Adventure context" });
  const context = within(panel);
  expect(screen.queryByRole("button", { name: "Context", exact: true })).not.toBeInTheDocument();
  expect(panel).toBeVisible();
  expect(context.queryByRole("searchbox")).not.toBeInTheDocument();
  fireEvent.click(context.getByRole("button", { name: "Add World reference" }));
  expect(context.getByRole("searchbox", { name: "Find an object" })).toBeVisible();
  fireEvent.change(context.getByLabelText("Show under"), { target: { value: "Location" } });
  fireEvent.click(await context.findByRole("button", { name: "Add Ironveil Warehouse" }));
  expect(context.getByRole("button", { name: "Open Ironveil Warehouse in the World viewer" })).toBeVisible();
  const storageKey = `dmb:world-plan-local-draft:v2:${owner}`;
  const draft = () => JSON.parse(readSelectedPlanDraft(storageKey)!).markdown as string;
  expect(draft()).toMatch(/^Location: .*#dmb-ref:graph-node:loc:ironveil-warehouse/);
  expect(draft()).toContain(markdown);
  fireEvent.click(screen.getByRole("button", { name: "Next card" }));
  expect(screen.getByRole("button", { name: "Show card: Yard" })).toHaveAttribute("aria-current", "true");
  expect(context.getByRole("button", { name: "Open Ironveil Warehouse in the World viewer" })).toBeVisible();
  expect(within(screen.getByRole("complementary", { name: "Card context" }))
    .queryByRole("button", { name: "Open Ironveil Warehouse in the World viewer" })).not.toBeInTheDocument();
  fireEvent.click(context.getByRole("button", { name: /Remove Ironveil Warehouse/ }));
  expect(draft()).toBe(markdown);
});

it("allows World chat on a blank Plan without starting a save", async () => {
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{
      schema_version: "dmb_world_container_record_v1",
      world_id: worldId,
      name: "Of Conks",
      source_root_relpath: "corpus/of-conks-cons-demo-markdown",
      created_at: "2026-01-01T00:00:00Z",
    }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [],
  });
  const create = vi.spyOn(liveApi,"createWorldOwnedPlan");
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await waitFor(() => expect(screen.getByTestId("world-plan-context-identity")).not.toHaveTextContent("none"));
  fireEvent.click(await screen.findByRole("button", {name:"Open"}));
  expect(await screen.findByLabelText("Message DungeonBuddy")).toBeEnabled();
  expect(postTurn).not.toHaveBeenCalled();

  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite");
  vi.useFakeTimers();
  await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
  expect(create).not.toHaveBeenCalled();
  expect(screen.getByTestId("world-owned-plan-markdown-editor").querySelector(".ProseMirror")).toHaveTextContent(/^$/);
  expect(prepare).not.toHaveBeenCalled();
  expect(commit).not.toHaveBeenCalled();
});

it("searches source passages for the initial saved scene without writing the Plan", async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockRejectedValueOnce(new Error("Fixture stops after request"));
  const write = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>);

  await openPlanToolboxTab("Sources");
  const prep = await screen.findByRole("region", {name: "Sources for Arrival"});
  fireEvent.click(within(prep).getByRole("button", {name: "Ask Buddy for sources"}));
  expect(post).not.toHaveBeenCalled();
  const composer = await screen.findByLabelText("Message DungeonBuddy");
  fireEvent.change(composer, {target: {value: "Where is the keeper waiting?"}});
  const find = screen.getByRole("button", {name: "Find source passages"});
  await waitFor(() => expect(find).toBeEnabled());
  fireEvent.click(find);

  await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
  expect(post.mock.calls[0]![0]).toMatchObject({
    plan_requested_operation: "discuss",
    playable_target: {kind: "scene", id: "scene:arrival"},
  });
  expect(write).not.toHaveBeenCalled();
});

it("retains the mounted Plan and typed question while browsing cards and collapsing the dock without dispatch", async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>);
  const input = await screen.findByLabelText("Message DungeonBuddy");
  await waitFor(() => expect(input).toBeEnabled());
  const reader = screen.getByRole("region", {name:"Plan workspace"});
  expect(screen.queryByRole("log")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Open", exact: true }));
  fireEvent.change(input, {target:{value:"Remember the warehouse"}});
  const transcript = screen.getByRole("log");
  fireEvent.click(screen.getByRole("button", { name: "Expand conversation fullscreen" }));
  expect(reader.isConnected).toBe(true);
  expect(reader).toHaveAttribute("hidden");
  expect(screen.getByRole("log")).toBe(transcript);
  expect(screen.getByLabelText("Message DungeonBuddy")).toBe(input);
  expect(input).toHaveValue("Remember the warehouse");
  fireEvent.click(screen.getByRole("button", { name: "Restore conversation dock" }));
  expect(reader).not.toHaveAttribute("hidden");
  expect(screen.getByRole("log")).toBe(transcript);
  const focusedScene = await screen.findByRole("region", {name:"Focused card"});
  expect(focusedScene).toHaveTextContent("Arrival");
  fireEvent.click(screen.getByRole("button", {name:"Close conversation",exact:true}));
  expect(transcript.isConnected).toBe(true);
  expect(input.isConnected).toBe(true);
  expect(screen.queryByRole("log")).not.toBeInTheDocument();
  await openPlanToolboxTab("Sources");
  fireEvent.click(await screen.findByRole("button", {name:"Ask Buddy for sources"}));
  expect(screen.getByRole("button", {name:"Find source passages"})).toBeInTheDocument();
  expect(screen.getByRole("region", {name:"Plan workspace"})).toBe(reader);
  expect(screen.getByLabelText("Message DungeonBuddy")).toBe(input);
  expect(screen.getByRole("log")).toBe(transcript);
  expect(input).toHaveValue("Remember the warehouse");
  expect(screen.queryByTestId("agent-interaction-chrome")).toBeNull();
  expect(screen.getAllByTestId("agent-interaction-open")).toHaveLength(1);
  expect(postTurn).not.toHaveBeenCalled();
});

it.each([false, true])("inserts, saves, and follows a scene button from Cards (existing choice: %s)", async existing => {
  const choice = [
    "<!-- dmb-playable-element:v2 kind=choice id=choice:arrival scene=scene:arrival -->",
    "### Continue to",
    "",
    "<!-- dmb-playable-element:v2 kind=option id=option:warehouse activates=scene:warehouse -->",
    "- Follow the lantern",
    "",
  ].join("\n");
  const source = existing ? twoScenePlanMarkdown.replace(
    "<!-- dmb-playable-element:v2 kind=scene id=scene:warehouse -->",
    choice + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:warehouse -->",
  ) : twoScenePlanMarkdown;
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, source);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}&view=cards`;
  window.history.replaceState({}, "", location);
  const save = vi.spyOn(liveApi, "savePlanEditor").mockRejectedValue(new Error("Fixture stops at the Plan writer"));
  render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  const card = await screen.findByRole("region", { name: "Focused card" });
  if (existing) {
    fireEvent.click(within(card).getByRole("button", { name: "Follow the lantern", exact: true }));
    expect(screen.getByRole("button", { name: "Show card: Warehouse" })).toHaveAttribute("aria-current", "true");
    fireEvent.click(screen.getByRole("button", { name: "Show card: Arrival" }));
  }
  const dom = card.querySelector(".ProseMirror") as HTMLElement & { editor: Editor };
  const editor = dom.editor;
  const original = editor.getJSON();
  vi.spyOn(editor.view, "posAtCoords").mockReturnValue({ pos: editor.state.selection.from, inside: 0 });
  const openForm = () => {
    fireEvent.contextMenu(dom, { clientX: 10, clientY: 10 });
    fireEvent.click(screen.getByRole("menuitem", { name: "Add card link" }));
    return within(screen.getByRole("form", { name: "Add card link" }));
  };
  const form = openForm();
  fireEvent.change(form.getByRole("textbox", { name: "Button label" }), { target: { value: "Go to the exchange" } });
  fireEvent.change(form.getByRole("combobox", { name: "Destination card" }), { target: { value: "scene:warehouse" } });
  fireEvent.click(form.getByRole("button", { name: "Add button", exact: true }));
  const button = within(card).getByRole("button", { name: "Go to the exchange", exact: true });
  expect(editor.state.doc.textContent.match(/Continue to/g)).toHaveLength(1);
  const authored = editor.getJSON();
  act(() => { editor.commands.undo(); });
  expect(editor.getJSON()).toEqual(original);
  act(() => { editor.commands.redo(); });
  expect(editor.getJSON()).toEqual(authored);
  expect(button.textContent).toBe("Go to the exchange");
  fireEvent.click(within(card).getByRole("button", { name: "Edit label for Go to the exchange" }));
  const edit = within(screen.getByRole("form", { name: "Edit card link label" }));
  fireEvent.change(edit.getByRole("textbox", { name: "Button label" }), { target: { value: "Enter the exchange" } });
  fireEvent.click(edit.getByRole("button", { name: "Save label" }));
  await waitFor(() => expect(save).toHaveBeenCalledWith(expect.objectContaining({
    markdown: expect.stringMatching(/activates=scene:warehouse -->\n- Enter the exchange/),
  })));
  fireEvent.click(within(card).getByRole("button", { name: "Enter the exchange", exact: true }));
  expect(screen.getByRole("button", { name: "Show card: Warehouse" })).toHaveAttribute("aria-current", "true");
});

it.each(["saved", "edited", "pending", "stale"])("reopens a %s final scene draft without repeating a normalized save", async mode => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  const markdown = twoScenePlanMarkdown + (mode === "edited" ? "Real edit.\n" : "\n");
  const pending = mode === "pending" ? { phase: "commit", base_revision: 6, prepared_revision: 7,
    base_markdown: "# Prior\n", markdown, edit_generation: 1 } : null;
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: record.document_id, title: record.title, markdown, revision: mode === "stale" ? 6 : 7,
    edit_generation: 1, pending_write: pending,
  }));
  const save = vi.spyOn(liveApi, "savePlanEditor").mockRejectedValue(new Error("Stop at prepare"));
  vi.useFakeTimers();
  await act(async () => {
    render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  });
  expect(screen.getByRole("region", { name: "Focused card" })).toBeInTheDocument();
  await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
  expect(save).toHaveBeenCalledTimes(mode === "edited" ? 1 : 0);
  const recovered = JSON.parse(readSelectedPlanDraft(key)!);
  expect(recovered.markdown).toBe(mode === "saved" ? twoScenePlanMarkdown : markdown);
  if (pending) expect(recovered.pending_write).toMatchObject(pending);
  if (mode === "stale") expect(recovered.revision).toBe(6);
});

it("restores Cards from the matching Plan URL after reopen and keeps the local editor draft", async () => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}&view=cards`;
  window.history.replaceState({}, "", location);
  const pageTree = (
    <SelectedWorldProvider locationSnapshot={location}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>
  );
  const firstMount = render(pageTree);
  const page = await screen.findByTestId("world-owned-plan");
  await screen.findByRole("region", { name: "Focused card" });
  const contextIdentity = screen.getByTestId("world-plan-context-identity").textContent;
  expect(contextIdentity).not.toBe("none");
  const editorSurface = screen.getByTestId("world-owned-plan-markdown-editor");
  const editor = editorSurface.querySelector("[contenteditable]");
  expect(editor).not.toBeNull();
  const tiptap = (editor as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
  act(() => { tiptap.commands.insertContent("Draft survives Cards and reload "); });
  const draftKey = `dmb:world-plan-local-draft:v2:${worldId}`;
  await waitFor(() => expect(JSON.parse(readSelectedPlanDraft(draftKey) ?? "null").markdown)
    .toContain("Draft survives Cards and reload"));

  const savedDraft = JSON.parse(readSelectedPlanDraft(draftKey) ?? "null").markdown;
  firstMount.unmount();

  render(pageTree);
  const reopenedPage = await screen.findByTestId("world-owned-plan");
  await screen.findByRole("region", { name: "Focused card" });
  expect(screen.getByTestId("world-plan-context-identity").textContent).toBe(contextIdentity);
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("Draft survives Cards and reload");
  expect(JSON.parse(readSelectedPlanDraft(draftKey) ?? "null").markdown).toBe(savedDraft);
});

it("clears the Cards route when opening a different saved Plan identity", async () => {
  const documentA = savedAgentPlanId;
  const documentB = "saved-plan-card-route-b";
  const recordA = mockSavedPlanForAgent(documentA, 7, 7, twoScenePlanMarkdown);
  const recordB = worldPlanRecord(documentB, worldId, 3);
  recordB.title = "Second Plan";
  vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [recordA, recordB],
  });
  const snapshot = (record: WorldOwnedPlanRecordV2, markdown: string) => ({
    schema_version: "dmb_workspace_document_snapshot_v2" as const,
    record,
    markdown,
    content_sha256: "c".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: record.revision,
  });
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockImplementation(async (id) =>
    id === documentB ? snapshot(recordB, "# Second Plan\n") : snapshot(recordA, twoScenePlanMarkdown));
  const location = `/plan?world=${worldId}&documentId=${documentA}&view=cards`;
  window.history.replaceState({}, "", location);
  render(
    <SelectedWorldProvider locationSnapshot={location}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const page = await screen.findByTestId("world-owned-plan");
  await screen.findByRole("region", { name: "Focused card" });

  await chooseAdventure(documentB);
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue("Second Plan"));
  expect(new URLSearchParams(window.location.search).get("documentId")).toBe(documentB);
  expect(new URLSearchParams(window.location.search).get("view")).toBeNull();
  expect(screen.queryByRole("button", { name: "Cards" })).not.toBeInTheDocument();
  expect(screen.getByTestId("world-plan-document-view")).not.toHaveAttribute("hidden");
  expect(screen.queryByRole("region", { name: "Focused card" })).not.toBeInTheDocument();
  expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", `document:${documentB}`);
});

it.each(["clean", "invalid", "array", "dirty", "deleted"])("prepares the first Ask from a checked snapshot (%s)", async mode => {
  mockSavedPlanForAgent();
  const snapshot = await liveApi.getWorldOwnedPlanSnapshot(savedAgentPlanId);
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({...snapshot,
    work_revision_id: mode === "array" ? ["00000000-0000-4000-8000-000000000004"] as unknown as string
      : "00000000-0000-4000-8000-000000000004", revision_n: mode === "invalid" ? 0 : 4});
  const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async request => worldPlanAgentResponse(request));
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>);
  await screen.findByTestId("world-owned-plan");
  await openPlanConversation();
  if (mode === "dirty") act(() => capturedPlanControls().changeTitle({target: {value: "Local title"}}));
  if (mode === "deleted") post.mockRejectedValueOnce(new liveApi.LiveApiError("Missing", 404, {
    code: "plan_missing", planContextFailure: {
      schema: "dmb_plan_world_graph_context_failure_v1", status: "pre_dispatch_failed",
      failure_code: "plan_missing", provider_dispatched: false, automatic_downgrade: false,
    },
  }));
  fireEvent.change(messageDungeonBuddyField(), {target: {value: "What Plan metadata can you see?"}});
  sendDiscussMessage();
  if (mode === "deleted") {
    await screen.findByText(/The saved Plan is no longer available/);
    expect(messageDungeonBuddyField()).toHaveValue("What Plan metadata can you see?");
    expect(screen.queryByRole("article", {name: "Submitted message"})).not.toBeInTheDocument();
    expect(Object.keys(localStorage).filter(k => k.startsWith("dmb:world-plan-pending-ask:v1:"))).toEqual([]);
  } else await screen.findByText(/The keeper is below the black arch/);
  expect(post.mock.calls[0]![0].primary_work).toMatchObject({
    expected_revision: 7, expected_revision_n: 4, expected_content_sha256: "b".repeat(64),
  });
  expect(liveApi.getWorldOwnedPlanCommittedRevision).toHaveBeenCalledTimes(mode === "clean" || mode === "deleted" ? 0 : 1);
});

it("binds Ask to the exact committed revision and complete current working draft", async () => {
  mockSavedPlanForAgent();
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => worldPlanAgentResponse(request));
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  expect(await screen.findByRole("region", { name: "World conversation" })).toBeInTheDocument();
  expect(messageDungeonBuddyField()).toBeEnabled();

  act(() => capturedPlanControls().changeTitle({ target: { value: "Unsaved local title" } }));
  fireEvent.change(messageDungeonBuddyField(), { target: { value: "What Plan metadata can you see?" } });
  sendDiscussMessage();
  await waitFor(() => {
    expect(screen.getByText(/The keeper is below the black arch\./)).toBeInTheDocument();
    expect(serverHistoryTurns[0].provenance.primary_work).toMatchObject({ object_revision: 7, revision_n: 4, content_sha256: "b".repeat(64) });
  });
  fireEvent.change(messageDungeonBuddyField(), { target: { value: "And what is its saved revision?" } });
  await waitFor(() => expect(screen.getByRole("button", {name: "Send message"})).toBeEnabled());
  sendDiscussMessage();
  await waitFor(() => expect(postTurn).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(screen.getAllByText(/The keeper is below the black arch\./)).toHaveLength(2));

  const [request, followUpRequest] = postTurn.mock.calls.map(([value]) => value);
  expect(followUpRequest.client_thread_id).not.toBe(request.client_thread_id);
  expect(followUpRequest.turn_id).not.toBe(request.turn_id);
  expect(Object.keys(request).sort()).toEqual([
    "client_thread_id",
    "client_work_state",
    "conversation_baseline",
    "graph_request",
    "graph_selection",
    "message",
    "owner_scope",
    "primary_work",
    "plan_context_policy",
    "plan_authoring_capture",
    "plan_placement_catalog",
    "schema",
    "surface",
    "turn_id",
  ].sort());
  expect(request).toMatchObject({
    schema: "dmb_agent_turn_request_v1",
    surface: { surface_id: "plan", instance_id: screen.getByTestId("world-plan-context-identity").textContent },
    owner_scope: { kind: "world", world_id: worldId },
    primary_work: {
      kind: "plan",
      object_id: savedAgentPlanId,
      expected_revision: 7,
      expected_revision_n: 4,
      expected_content_sha256: "b".repeat(64),
    },
    client_work_state: "saved_dirty",
    graph_request: { mode: "none" },
    graph_selection: null,
    plan_context_policy: { schema: "dmb_plan_context_policy_v2", policy: "auto_plan_world", graph_source: "reviewed_native_graph" },
    message: "What Plan metadata can you see?",
  });
  expect(request.plan_authoring_capture?.draft_markdown).toBe(defaultMarkdownDocumentAdapter.exportMarkdown(JSON.parse(request.plan_authoring_capture!.editor_json)));
  expect(JSON.stringify(request)).not.toContain("Of Conks Session Plan");
  expect(JSON.stringify(request)).not.toContain(`out/workspace/plan/${savedAgentPlanId}.md`);
  expect(JSON.stringify(request)).not.toContain(planAgentNamespace());

  expect(serverHistoryTurns).toHaveLength(2);
  const conversation = screen.getByRole("region", { name: "World conversation" });
  await waitFor(() => expect(conversation.querySelectorAll("article[data-sequence]")).toHaveLength(2));
  const renderedTurns = [...conversation.querySelectorAll("article[data-sequence]")];
  expect(renderedTurns.map((turn) => turn.getAttribute("data-sequence"))).toEqual(["1", "2"]);
  expect(renderedTurns[0]).toHaveTextContent("What Plan metadata can you see?");
  expect(renderedTurns[1]).toHaveTextContent("And what is its saved revision?");
  for (const details of within(conversation).queryAllByText("Trace", {selector: "summary"})) if (!details.closest("details")?.open) fireEvent.click(details);
  await waitFor(() => expect(renderedTurns.every((turn) => turn.textContent?.includes(`plan ${savedAgentPlanId} · revision 4`))).toBe(true));
  expect(conversationLibraryApi.readActiveConversationMessages).toHaveBeenCalledWith(worldId, undefined, expect.any(AbortSignal), undefined);
  expect(vi.mocked(liveApi.getWorldAgentConversationHistory).mock.calls.every(([, options]) => options?.limit === 1)).toBe(true);
  expect(liveApi.getWorldOwnedPlanCommittedRevision).toHaveBeenCalledTimes(1);
  expect(serverHistoryTurns.map((turn) => turn.user_text)).toEqual([
    "What Plan metadata can you see?", "And what is its saved revision?",
  ]);
  expect(serverHistoryTurns.every((turn) => turn.provenance.primary_work.object_id === savedAgentPlanId)).toBe(true);
  expect(localStorage.getItem(threadStorageKey(planAgentNamespace(), request.client_thread_id))).toBeNull();
  expect(JSON.stringify(localStorage)).not.toContain(savedAgentPlanText);
  expect(JSON.stringify(localStorage)).not.toContain("MUST_NOT_BE_PERSISTED");
});

it("targets the current focused scene and records its immutable saved basis", async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async request => worldPlanAgentResponse(request));
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>);
  const conversation = await openPlanConversation();
  await screen.findByRole("region", { name: "Focused card" });
  expect(screen.queryByRole("button", { name: /Select for Ask|Selected for Ask|Back to outline/ })).not.toBeInTheDocument();
  act(() => capturedPlanControls().changeTitle({ target: { value: "Unsaved local title" } }));
  fireEvent.change(messageDungeonBuddyField(conversation), { target: { value: "What happens at the arrival?" } });
  sendDiscussMessage(conversation);
  await waitFor(() => expect(post).toHaveBeenCalledOnce());
  expect(post.mock.calls[0][0]).toMatchObject({
    playable_target: { schema: "dmb_plan_playable_target_v1", kind: "scene", id: "scene:arrival" },
    primary_work: { object_id: savedAgentPlanId, expected_revision: 7, expected_revision_n: 4, expected_content_sha256: "b".repeat(64) },
    client_work_state: "saved_dirty",
  });
  expect(JSON.stringify(post.mock.calls[0][0])).not.toContain(currentTwoScenePlanMarkdown);
  await within(conversation).findByText("The keeper is below the black arch.");
  expect(serverHistoryTurns[0].provenance.supporting_work).toMatchObject([{ object_id: "scene:arrival", revision: "v2" }]);
  expect(serverHistoryTurns[0].provenance.primary_work).toMatchObject({ object_revision: 7, revision_n: 4 });
});

it("keeps submitted scene identity fixed while focus changes during basis verification", async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const getCommitted = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision);
  const basis = await liveApi.getWorldOwnedPlanCommittedRevision(savedAgentPlanId);
  const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async request => worldPlanAgentResponse(request));
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>);
  const conversation = await openPlanConversation();
  const reader = await screen.findByRole("region", { name: "Focused card" });
  let release!: (value: WorldOwnedCommittedRevisionV2) => void;
  getCommitted.mockImplementationOnce(() => new Promise(resolve => { release = resolve; }));
  fireEvent.change(messageDungeonBuddyField(conversation), { target: { value: "What happens at the arrival?" } });
  sendDiscussMessage(conversation);
  await waitFor(() => expect(release).toBeTypeOf("function"));
  fireEvent.click(within(screen.getByTestId("surface-context-host")).getByRole("button", { name: "Next card" }));
  expect(screen.getByRole("button", { name: "Show card: Warehouse" })).toHaveAttribute("aria-current", "true");
  await act(async () => { release(basis); });
  await waitFor(() => expect(post).toHaveBeenCalledOnce());
  expect(post.mock.calls[0][0].playable_target).toEqual({ schema: "dmb_plan_playable_target_v1", kind: "scene", id: "scene:arrival" });
  await within(conversation).findByText("The keeper is below the black arch.");
  expect(serverHistoryTurns[0].provenance.supporting_work[0].object_id).toBe("scene:arrival");
});

it("follows focused Scene for a new Ask and Edit while a pending Ask retains its captured scene", async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const lookup = vi.spyOn(await import('../combat/sceneTemplatesApi'), 'getSceneTemplate')
    .mockRejectedValue(new Error('Combat unavailable'));
  const finishTurns: Array<(response: WorldPlanAgentTurnResponse) => void> = [];
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(() => (
    new Promise((resolve) => { finishTurns.push(resolve); })
  ));
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  const page = await screen.findByTestId("world-owned-plan");
  await openPlanConversation();

  const reader = await screen.findByRole("region", { name: "Focused card" });
  const conversation = savedWorldPlanConversation();
  expect(await within(conversation).findByRole("group", { name: "Question focus" })).toHaveTextContent("Arrival");
  openAdvancedDetails(conversation);
  expect(within(conversation).getByText(/Card basis · object revision 7 · SHA-256/)).toBeInTheDocument();
  expect(within(reader).queryByRole("button", { name: "Select for Edit" })).not.toBeInTheDocument();
  expect(within(conversation).getByRole("group", { name: "Selected change target" })).toHaveTextContent("Arrival");

  fireEvent.change(messageDungeonBuddyField(conversation), { target: { value: "What happens at the arrival?" } });
  sendDiscussMessage(conversation);
  await waitFor(() => expect(postTurn).toHaveBeenCalledTimes(1));
  const request = postTurn.mock.calls[0]![0];
  expect(request.playable_target).toEqual({ schema: "dmb_plan_playable_target_v1", kind: "scene", id: "scene:arrival" });
  expect(request.primary_work).toMatchObject({ expected_revision: 7, expected_content_sha256: "b".repeat(64) });

  fireEvent.click(within(screen.getByTestId("surface-context-host")).getByRole("button", { name: "Next card" }));
  expect(within(savedWorldPlanConversation()).getByRole("group", { name: "Question focus" })).toHaveTextContent("Warehouse");
  expect(within(savedWorldPlanConversation()).getByRole("group", { name: "Selected change target" })).toHaveTextContent("Warehouse");
  expect(postTurn).toHaveBeenCalledTimes(1);

  await act(async () => finishTurns[0]!(worldPlanAgentResponse(request)));
  expect(await within(conversation).findByText(/Playable target: scene scene:arrival · marker grammar v2/)).toBeInTheDocument();
  expect(within(conversation).getByRole("group", { name: "Question focus" })).toHaveTextContent("Warehouse");
  expect(within(conversation).getByRole("group", { name: "Selected change target" })).toHaveTextContent("Warehouse");
  expect(postTurn).toHaveBeenCalledTimes(1);

  fireEvent.change(messageDungeonBuddyField(conversation), { target: { value: "What is happening at the warehouse?" } });
  sendDiscussMessage(conversation);
  await waitFor(() => expect(postTurn).toHaveBeenCalledTimes(2));
  const warehouseRequest = postTurn.mock.calls[1]![0];
  expect(warehouseRequest.playable_target).toEqual({ schema: "dmb_plan_playable_target_v1", kind: "scene", id: "scene:warehouse" });
  expect(warehouseRequest.primary_work).toMatchObject({ expected_revision: 7, expected_content_sha256: "b".repeat(64) });
  await act(async () => finishTurns[1]!(worldPlanAgentResponse(warehouseRequest)));
  expect(await within(conversation).findByText(/Playable target: scene scene:warehouse · marker grammar v2/)).toBeInTheDocument();
  expect(lookup).toHaveBeenCalledWith(expect.objectContaining({sceneId:'scene:warehouse'}));
  expect(postTurn).toHaveBeenCalledTimes(2);
});

it("clears the previous saved Ask target when focus moves to a draft-only Scene", async () => {
  const committedMarkdown = twoScenePlanMarkdown.replace(
    /<!-- dmb-playable-element:v2 kind=scene id=scene:warehouse -->[\s\S]*$/,
    "",
  );
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, committedMarkdown);
  localStorage.setItem(`dmb:world-plan-local-draft:v2:${worldId}`, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: savedAgentPlanId,
    title: "Of Conks Session Plan",
    markdown: twoScenePlanMarkdown,
    revision: 7,
    edit_generation: 1,
  }));
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  const committedRevision = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision);
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  const page = await screen.findByTestId("world-owned-plan");
  await openPlanConversation();
  const reader = await screen.findByRole("region", { name: "Focused card" });
  const conversation = savedWorldPlanConversation();
  expect(within(conversation).getByRole("group", { name: "Question focus" })).toHaveTextContent("Arrival");
  fireEvent.change(messageDungeonBuddyField(conversation), { target: { value: "A question not yet sent" } });

  fireEvent.click(within(screen.getByTestId("surface-context-host")).getByRole("button", { name: "Next card" }));
  expect(screen.getByRole("button", {name:"Show card: Warehouse"})).toHaveAttribute("aria-current","true");
  expect(within(conversation).queryByRole("group", { name: "Question focus" })).not.toBeInTheDocument();
  expect(messageDungeonBuddyField(conversation)).toHaveValue("A question not yet sent");
  expect(postTurn).not.toHaveBeenCalled();
  expect(committedRevision).toHaveBeenCalledTimes(1);
  expect(window.location.pathname + window.location.search).toBe(`/plan?world=${worldId}&documentId=${savedAgentPlanId}`);
});

it("connects and revokes the local Agent and Graph session from Settings", async () => {
  mockSavedPlanForAgent();
  const connect = vi.spyOn(liveApi, "connectNativeGraphSession").mockResolvedValue("test-csrf");
  const revoke = vi.spyOn(liveApi, "revokeNativeGraphSession").mockResolvedValue();
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  await openPlanConversation();
  const newConversation = screen.getByRole("button", { name: "New conversation" });
  expect(newConversation.closest(".conversation-dock__header")).toBeInTheDocument();
  expect(newConversation.querySelector("svg")).toBeInTheDocument();
  expect(newConversation).toHaveAttribute("title", "New conversation");
  fireEvent.click(screen.getByTitle("Conversation options"));
  expect(screen.getByTitle("Conversation options").closest("details")).not.toContainElement(newConversation);
  fireEvent.click(await screen.findByRole("button", { name: "Settings" }));
  expect(screen.queryByLabelText("Local operator credential")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Connect local session" }));
  expect(connect).toHaveBeenCalledOnce();
  expect(await screen.findByText("Local Agent and Graph session active.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Revoke local session" }));
  expect(revoke).toHaveBeenCalledOnce();
  expect(await screen.findByText("Local Agent and Graph session revoked.")).toBeInTheDocument();
});

it("keeps completed server Ask transcripts and provider trace payloads out of browser storage", async () => {
  mockSavedPlanForAgent();
  const requestId = "resp_plan_receipt_1";
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
    const response = worldPlanAgentResponse(request);
    response.answer.trace = {
      schema: "dmb_agent_turn_trace_v1",
      trace_id: "plan-trace-receipt",
      runtime: "process_isolated",
      backend: "hermes",
      mode: "hermes_graph_agent",
      provider: "openai-api",
      model: "gpt-5.4",
      started_at: "2026-09-30T00:00:00Z",
      completed_at: "2026-09-30T00:00:01Z",
      elapsed_ms: 1000,
      status: "ok",
      usage: {
        available: true,
        status: "reported",
        input_tokens: 10,
        output_tokens: 2,
        total_tokens: 12,
      },
      cost: { status: "estimated", usd: 0.000055, priced_call_count: 1, unpriced_call_count: 0 },
      model_calls: [{
        call_id: "call-1",
        runtime_api_request_id: requestId,
        sequence: 1,
        status: "ok",
        provider: "openai-api",
        requested_model: "gpt-5.4",
        response_model: "gpt-5.4",
        duration_ms: 900,
        usage: {
          available: true,
          status: "reported",
          input_tokens: 10,
          output_tokens: 2,
          total_tokens: 12,
        },
        cost: { status: "estimated", usd: 0.000055 },
        request: { body: "RAW_PROMPT_SECRET" },
      }],
      steps: [],
      context_summary: {},
      artifact_refs: [],
      warnings: [],
      prompt_preview: "RAW_PROMPT_SECRET",
      prompt: "RAW_PROMPT_SECRET",
      messages: [{ role: "user", content: "RAW_PROMPT_SECRET" }],
    };
    return response;
  });
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  fireEvent.change(messageDungeonBuddyField(), { target: { value: "What trace receipts are available?" } });
  sendDiscussMessage();
  expect(await screen.findByText(/The keeper is below the black arch\./)).toBeInTheDocument();

  const request = postTurn.mock.calls[0][0];
  expect(serverHistoryTurns[0]).toMatchObject({ turn_id: request.turn_id, lifecycle_status: "completed" });
  expect(localStorage.getItem(threadStorageKey(planAgentNamespace(), request.client_thread_id))).toBeNull();
  expect(JSON.stringify(localStorage)).not.toContain(requestId);
  expect(JSON.stringify(localStorage)).not.toContain("RAW_PROMPT_SECRET");
});

it("lets a saved World Plan opt into diagnostics before its first Agent turn", async () => {
  mockSavedPlanForAgent();
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  const conversation = await screen.findByRole("region", { name: "World conversation" });
  openAdvancedDetails(conversation);
  const offButton = within(conversation).getByRole("button", { name: "Show trace details" });
  expect(offButton).toHaveAttribute("aria-pressed", "false");
  expect(localStorage.getItem(activeThreadStorageKey(planAgentNamespace(), "plan", savedAgentPlanId))).toBeNull();

  fireEvent.click(offButton);
  expect(within(conversation).getByRole("button", { name: "Hide trace details" })).toHaveAttribute("aria-pressed", "true");
  const threadId = localStorage.getItem(activeThreadStorageKey(planAgentNamespace(), "plan", savedAgentPlanId));
  expect(threadId).toBeNull();
  expect(postTurn).not.toHaveBeenCalled();
});

it("keeps the trace toggle disabled while the first World Plan Agent turn is pending", async () => {
  mockSavedPlanForAgent();
  let finishTurn: ((response: WorldPlanAgentTurnResponse) => void) | undefined;
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation((request) => (
    new Promise((resolve) => {
      finishTurn = resolve;
    })
  ));
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  const conversation = await screen.findByRole("region", { name: "World conversation" });
  fireEvent.change(messageDungeonBuddyField(conversation), { target: { value: "What metadata is available?" } });
  sendDiscussMessage(conversation);
  await waitFor(() => expect(postTurn).toHaveBeenCalledTimes(1));

  openAdvancedDetails(conversation);
  expect(within(conversation).getByRole("button", { name: "Show trace details" })).toBeDisabled();
  act(() => finishTurn?.(worldPlanAgentResponse(postTurn.mock.calls[0][0])));
  expect(await screen.findByText(/The keeper is below the black arch\./)).toBeInTheDocument();
  expect(within(conversation).getByRole("button", { name: "Show trace details" })).toBeEnabled();
  expect(postTurn).toHaveBeenCalledTimes(1);
});

it("reveals a stored World Plan call mode after rehydrate only when diagnostics are enabled", async () => {
  mockSavedPlanForAgent();
  const thread = createAgentInteractionThread(
    planAgentNamespace(),
    null,
    "plan",
    "hermes",
    "Continuity witness",
    savedAgentPlanId,
  );
  const storedTurnId = "stored-continuity-witness-turn";
  const trace: AgentInteractionTrace = {
    schema: "dmb_agent_turn_trace_v1",
    trace_id: "stored-continuity-witness-trace",
    agent_thread_id: thread.threadId,
    turn_id: storedTurnId,
    runtime: "process_isolated",
    backend: "hermes",
    mode: "hermes_graph_agent",
    provider: "openai-api",
    model: "gpt-6-luna",
    started_at: "2026-10-01T00:00:00.000Z",
    completed_at: "2026-10-01T00:00:01.000Z",
    elapsed_ms: 1000,
    status: "ok",
    usage: {
      available: true,
      status: "reported",
      input_tokens: 528,
      output_tokens: 78,
      total_tokens: 606,
    },
    cost: { status: "unavailable", usd: null },
    model_calls: [{
      call_id: "stored-continuity-witness-call",
      sequence: 1,
      status: "ok",
      provider: "openai-api",
      requested_model: "gpt-6-luna",
      response_model: "gpt-6-luna",
      api_mode: "codex_responses",
      usage: {
        available: true,
        status: "reported",
        input_tokens: 528,
        output_tokens: 78,
        total_tokens: 606,
      },
      cost: { status: "unavailable", usd: null },
    }],
    spans: [],
    steps: [],
    context_summary: {},
    artifact_refs: [],
    warnings: [],
  };
  thread.turns = [{
    turnId: storedTurnId,
    askedAt: "2026-10-01T00:00:00.000Z",
    completedAt: "2026-10-01T00:00:01.000Z",
    question: "For continuity, remember the silver fox chose periwinkle.",
    answer: "Periwinkle",
    backend: "hermes",
    status: "ok",
    trace,
  }];
  persistAgentThread(thread);
  const legacyBytes = localStorage.getItem(threadStorageKey(planAgentNamespace(), thread.threadId));
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  const mountPlan = () => render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  const firstMount = mountPlan();
  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  const firstConversation = await screen.findByRole("region", { name: "World conversation" });
  openAdvancedDetails(firstConversation);
  const offButton = within(firstConversation).getByRole("button", { name: "Show trace details" });
  expect(offButton).toHaveAttribute("aria-pressed", "false");
  expect(within(firstConversation).queryByTestId("agent-trace-model-calls")).not.toBeInTheDocument();

  fireEvent.click(offButton);
  const firstCalls = await within(firstConversation).findByTestId("agent-trace-model-calls");
  const firstInspector = firstCalls.closest("details");
  expect(firstInspector).not.toHaveAttribute("open");
  fireEvent.click(within(firstInspector!).getByText("Advanced diagnostics"));
  expect(within(firstInspector!).getByText("API mode")).toBeInTheDocument();
  expect(within(firstInspector!).getByText("codex_responses")).toBeInTheDocument();
  expect(loadAgentThreadById(planAgentNamespace(), thread.threadId)?.uiState?.traceVisible).not.toBe(true);
  expect(localStorage.getItem(threadStorageKey(planAgentNamespace(), thread.threadId))).toBe(legacyBytes);
  expect(postTurn).not.toHaveBeenCalled();

  firstMount.unmount();
  mountPlan();
  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  const reloadedConversation = await screen.findByRole("region", { name: "World conversation" });
  openAdvancedDetails(reloadedConversation);
  expect(within(reloadedConversation).getByRole("button", { name: "Show trace details" })).toHaveAttribute("aria-pressed", "false");
  expect(within(reloadedConversation).queryByTestId("agent-trace-model-calls")).not.toBeInTheDocument();
  fireEvent.click(within(reloadedConversation).getByRole("button", { name: "Show trace details" }));
  const reloadedCalls = await within(reloadedConversation).findByTestId("agent-trace-model-calls");
  const reloadedInspector = reloadedCalls.closest("details");
  expect(reloadedInspector).not.toHaveAttribute("open");
  fireEvent.click(within(reloadedInspector!).getByText("Advanced diagnostics"));
  expect(within(reloadedInspector!).getByText("codex_responses")).toBeInTheDocument();
  expect(localStorage.getItem(threadStorageKey(planAgentNamespace(), thread.threadId))).toBe(legacyBytes);
  expect(postTurn).not.toHaveBeenCalled();
});

it("keeps Ask disabled for an unresolved pending write", async () => {
  mockSavedPlanForAgent();
  localStorage.setItem(`dmb:world-plan-local-draft:v2:${worldId}`, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: savedAgentPlanId,
    title: "Of Conks Session Plan",
    markdown: savedAgentPlanText,
    revision: 7,
    edit_generation: 1,
    pending_write: {
      phase: "commit",
      base_revision: 7,
      prepared_revision: 8,
      base_markdown: "# Previous committed Plan\n",
      markdown: savedAgentPlanText,
      edit_generation: 1,
    },
  }));
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  expect(await screen.findByText("Conversation paused while the Plan is saving.")).toBeInTheDocument();
  expect(messageDungeonBuddyField()).toBeEnabled();
  expect(within(screen.getByRole("region", { name: "World conversation" })).getByRole("button", { name: "Send message" })).toBeDisabled();
  expect(postTurn).not.toHaveBeenCalled();
});

it("isolates Plan conversations when switching saved documents and after reload", async () => {
  const documentA = savedAgentPlanId;
  const documentB = "saved-plan-agent-test-b";
  const recordA = mockSavedPlanForAgent(documentA);
  const recordB = worldPlanRecord(documentB, worldId, 4);
  recordB.title = "Second Of Conks Plan";
  const snapshot = (record: WorldOwnedPlanRecordV2, text: string) => ({
    schema_version: "dmb_workspace_document_snapshot_v2" as const,
    record,
    markdown: text,
    content_sha256: "d".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: record.revision,
  });
  vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [recordA, recordB],
  });
  vi.mocked(liveApi.getWorkspaceDocumentAny).mockResolvedValue(recordA);
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockImplementation(async (id) =>
    id === documentB ? snapshot(recordB, "# Second Plan text\n") : snapshot(recordA, savedAgentPlanText));

  const makeThread = (documentId: string, answer: string) => {
    const thread = createAgentInteractionThread(
      planAgentNamespace(documentId), null, "plan", "hermes", `${documentId} conversation`, documentId,
    );
    thread.turns = [{
      turnId: `${documentId}-turn`,
      askedAt: "2026-09-30T00:00:00Z",
      completedAt: "2026-09-30T00:00:01Z",
      question: `${documentId} question`,
      answer,
      backend: "hermes",
      status: "ok",
      agentTurnResolved: null,
    }];
    persistAgentThread(thread);
  };
  makeThread(documentA, "Plan A transcript answer");
  makeThread(documentB, "Plan B transcript answer");

  const view = render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${documentA}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );
  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  await waitFor(() => expect(screen.getByText("Plan A transcript answer")).toBeInTheDocument());

  await chooseAdventure(documentB);
  await waitFor(() => expect(screen.getByText("Plan B transcript answer")).toBeInTheDocument());
  expect(screen.queryByText("Plan A transcript answer")).not.toBeInTheDocument();
  await chooseAdventure(documentA);
  await waitFor(() => expect(screen.getByText("Plan A transcript answer")).toBeInTheDocument());
  expect(screen.queryByText("Plan B transcript answer")).not.toBeInTheDocument();

  view.unmount();
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${documentA}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );
  await openPlanConversation();
  await waitFor(() => expect(screen.getByText("Plan A transcript answer")).toBeInTheDocument());
  expect(screen.queryByText("Plan B transcript answer")).not.toBeInTheDocument();
});

it("retains a completed pending turn with its original Plan provenance after changing documents", async () => {
  const documentA = savedAgentPlanId;
  const documentB = "saved-plan-agent-test-b";
  const recordA = mockSavedPlanForAgent(documentA);
  const recordB = worldPlanRecord(documentB, worldId, 4);
  recordB.title = "Second Of Conks Plan";
  const snapshot = (record: WorldOwnedPlanRecordV2, markdown: string) => ({
    schema_version: "dmb_workspace_document_snapshot_v2" as const,
    record,
    markdown,
    content_sha256: record.document_id===documentA?"b".repeat(64):"e".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: record.revision,
  });
  vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [recordA, recordB],
  });
  vi.mocked(liveApi.getWorkspaceDocumentAny).mockResolvedValue(recordA);
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockImplementation(async (id) =>
    id === documentB ? snapshot(recordB, "# Second Plan text\n") : snapshot(recordA, savedAgentPlanText));
  let resolveTurn!: (value: WorldPlanAgentTurnResponse) => void;
  const pendingTurn = new Promise<WorldPlanAgentTurnResponse>((resolve) => { resolveTurn = resolve; });
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockReturnValue(pendingTurn);

  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${documentA}`}>
      <WorldHostedPlanPage />
    </SelectedWorldProvider>,
  );
  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  fireEvent.change(messageDungeonBuddyField(), { target: { value: "This answer belongs only to Plan A." } });
  sendDiscussMessage();
  await waitFor(() => expect(postTurn).toHaveBeenCalledTimes(1));
  const request = postTurn.mock.calls[0][0];

  await chooseAdventure(documentB);
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue(recordB.title));
  await act(async () => resolveTurn(worldPlanAgentResponse(request)));

  await screen.findByText("The keeper is below the black arch.");
  expect(serverHistoryTurns[0].provenance.primary_work.object_id).toBe(documentA);
  expect(screen.getByLabelText("Load Adventure")).toHaveValue(documentB);
  expect(postTurn).toHaveBeenCalledOnce();
  expect(localStorage.getItem(threadStorageKey(planAgentNamespace(documentA), request.client_thread_id))).toBeNull();
  expect(localStorage.getItem(activeThreadStorageKey(planAgentNamespace(documentA), "plan", documentA))).toBeNull();
});

it("does not send the prepared revision while its Plan save is still committing", async () => {
  const record = mockSavedPlanForAgent();
  let releasePrepare!: (value: Awaited<ReturnType<typeof liveApi.prepareTiptapMarkdownWrite>>) => void;
  const pendingPrepare = new Promise<Awaited<ReturnType<typeof liveApi.prepareTiptapMarkdownWrite>>>((resolve) => {
    releasePrepare = resolve;
  });
  let releaseCommit!: (value: Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>) => void;
  const pendingCommit = new Promise<Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>>((resolve) => {
    releaseCommit = resolve;
  });
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockReturnValue(pendingPrepare);
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockReturnValue(pendingCommit);
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  expect(await screen.findByLabelText("Message DungeonBuddy")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  await waitFor(() => expect(prepare).toHaveBeenCalledTimes(1));
  expect(screen.getByText("Conversation paused while the Plan is saving.")).toBeInTheDocument();
  expect(messageDungeonBuddyField()).toBeEnabled();
  expect(within(screen.getByRole("region", { name: "World conversation" })).getByRole("button", { name: "Send message" })).toBeDisabled();
  expect(postTurn).not.toHaveBeenCalled();

  await act(async () => releasePrepare({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: record.title,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: 8,
    file_exists: true,
    writer_ok: true,
    writer_confirm_token: "prepared-token",
    warnings: [],
    diagnostics: [],
  }));
  await waitFor(() => expect(commit).toHaveBeenCalledTimes(1));
  expect(messageDungeonBuddyField()).toBeEnabled();
  expect(postTurn).not.toHaveBeenCalled();

  await act(async () => releaseCommit({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: record.title,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: 8,
    committed_revision: 8,
    committed_record: { ...record, revision: 8 },
    normalized_content_sha256: "c".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  }));
  await screen.findByText("Saved to this World.");
});

const invalidWorldPlanResponses: Array<[string, (response: WorldPlanAgentTurnResponse) => void]> = [
  ["a different Plan ID", (response) => { response.primary_work.object_id = "another-plan"; }],
  ["a different expected revision", (response) => { response.primary_work.expected_revision = 8; }],
  ["a missing committed content basis", (response) => { response.primary_work.content_basis = null; }],
  ["a different committed World", (response) => { response.primary_work.content_basis!.world_id = "another-world"; }],
  ["a different committed Plan", (response) => { response.primary_work.content_basis!.document_id = "another-plan"; }],
  ["a different committed object revision", (response) => { response.primary_work.content_basis!.object_revision += 1; }],
  ["a different committed revision number", (response) => { response.primary_work.content_basis!.revision_n += 1; }],
  ["a different committed digest", (response) => { response.primary_work.content_basis!.content_sha256 = "c".repeat(64); }],
  ["a contradictory used revision", (response) => { response.primary_work.revision_used = 8; }],
  ["a different top-level thread ID", (response) => { response.client_thread_id = "another-thread"; }],
  ["a different nested thread ID", (response) => { response.conversation.client_thread_id = "another-thread"; }],
  ["a different top-level turn ID", (response) => { response.turn_id = "another-turn"; }],
  ["a different nested turn ID", (response) => { response.conversation.turn_id = "another-turn"; }],
  ["a different surface instance", (response) => { response.surface.instance_id = "another-surface"; }],
  ["a rejected surface paired with a valid answer", (response) => { response.surface.status = "rejected"; }],
  ["an unavailable surface paired with a valid answer", (response) => { response.surface.status = "unavailable"; }],
  ["a requested graph", (response) => { response.graph.status = "ready"; }],
  ["graph scope data despite no graph request", (response) => { response.graph.world_id = worldId; }],
  ["a graph focus despite no graph request", (response) => { response.graph.focus = { node_id: "node-1" }; }],
  ["a graph-grounded answer", (response) => { response.answer.graph_grounded = true; }],
  ["an error answer", (response) => { response.answer.status = "error"; }],
  ["a blank answer", (response) => { response.answer.text = "  "; }],
  ["a malformed answer shape", (response) => { delete (response.answer as { trace?: Record<string, unknown> }).trace; }],
];

it.each(invalidWorldPlanResponses)("refuses an unacknowledged reply and retains exact recovery for %s", async (_description, mutate) => {
  mockSavedPlanForAgent();
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
    const response = worldPlanAgentResponse(request);
    // No durable APP acknowledgement is modeled for this malformed delivery.
    serverHistoryTurns.pop();
    mutate(response);
    return response;
  });
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  fireEvent.change(messageDungeonBuddyField(), { target: { value: "Question that must not be saved" } });
  sendDiscussMessage();
  await screen.findByText(/1 saved Ask outcome needs a history check/);
  expect(postTurn).toHaveBeenCalledTimes(1);

  const request = postTurn.mock.calls[0][0];
  const recovery = Object.keys(localStorage).filter(key => key.startsWith("dmb:world-plan-pending-ask:v1:"))
    .map(key => JSON.parse(readSelectedPlanDraft(key)!));
  expect(recovery).toHaveLength(1);
  expect(recovery[0].request).toEqual(request);
  const namespace = planAgentNamespace();
  expect(localStorage.getItem(threadStorageKey(namespace, request.client_thread_id))).toBeNull();
  expect(localStorage.getItem(activeThreadStorageKey(namespace, "plan", savedAgentPlanId))).toBeNull();
  expect(screen.queryByText("DungeonBuddy: Question that must not be saved")).not.toBeInTheDocument();
  expect(screen.queryByText(/The keeper is below the black arch\./)).not.toBeInTheDocument();
});

it("stops before the Agent call when the committed Plan changed since this view loaded", async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 8);
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  const startWork = vi.spyOn(BrowserReplyTiming.prototype, "startSendWork");
  const revisionRead = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision);
  const readRevision = revisionRead.getMockImplementation()!;
  revisionRead.mockImplementation(async (id, revision, observe) => {
    observe?.("committed-revision-request")?.("a".repeat(32));
    observe?.("committed-revision-json")?.();
    return readRevision(id, revision);
  });
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
      <AgentEnabledPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await openPlanConversation();
  fireEvent.change(messageDungeonBuddyField(), { target: { value: "Question that must not be sent" } });
  sendDiscussMessage();

  expect(await screen.findByRole("alert")).toHaveTextContent(/committed Plan changed|Refresh the Plan/i);
  expect(postTurn).not.toHaveBeenCalled();
  expect(revisionRead).toHaveBeenLastCalledWith(savedAgentPlanId, undefined, expect.any(Function));
  expect(revisionRead.mock.calls.filter(([, , observe]) => observe)).toHaveLength(1);
  expect(startWork.mock.calls.map(([step]) => step)).toEqual(expect.arrayContaining([
    "committed-revision-request", "committed-revision-json", "committed-revision-verification",
  ]));
  const timing = startWork.mock.instances.at(-1)!;
  expect(timing.sendIntervals().filter(({step}) => step.startsWith("committed-revision"))).toEqual([
    expect.objectContaining({step: "committed-revision-request", endMs: expect.any(Number), serverRequestId: "a".repeat(32)}),
    expect.objectContaining({step: "committed-revision-json", endMs: expect.any(Number)}),
    expect.objectContaining({step: "committed-revision-verification", endMs: expect.any(Number)}),
  ]);
  expect(localStorage.getItem(activeThreadStorageKey(planAgentNamespace(), "plan", savedAgentPlanId))).toBeNull();
});

it("preserves a scoped legacy provider pointer without a render-phase update or thread rewrite", async () => {
  const namespace = planAgentNamespace();
  const legacyThread = createAgentInteractionThread(namespace, null, "plan", "hermes", "Legacy Plan thread", savedAgentPlanId);
  legacyThread.hermesSession = { sessionId: "legacy-provider-pointer", runtime: "api" };
  persistAgentThread(legacyThread);
  const storedThreadKey = threadStorageKey(namespace, legacyThread.threadId);
  const legacyBytes = localStorage.getItem(storedThreadKey);
  const setItem = vi.spyOn(Storage.prototype, "setItem");
  const consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);
  mockSavedPlanForAgent();

  render(
    <StrictMode>
      <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}>
        <AgentEnabledPlanPage />
      </SelectedWorldProvider>
    </StrictMode>,
  );
  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  await waitFor(() => {
    const stored = JSON.parse(localStorage.getItem(storedThreadKey) ?? "null");
    expect(stored.hermesSession).toEqual({ sessionId: "legacy-provider-pointer", runtime: "api" });
  });
  expect(JSON.parse(localStorage.getItem(storedThreadKey) ?? "null").turns).toEqual([]);
  expect(JSON.parse(localStorage.getItem(threadIndexStorageKey(namespace, "plan", savedAgentPlanId)) ?? "{}").threads[0].hermesSessionId).toBe("legacy-provider-pointer");
  expect(setItem.mock.calls.filter(([key]) => key === storedThreadKey)).toHaveLength(0);
  expect(localStorage.getItem(storedThreadKey)).toBe(legacyBytes);
  expect(consoleError.mock.calls.flat().join(" ")).not.toMatch(/Cannot update a component.*while rendering/i);
});

it("saves a blank managed World Plan through the exact World-scoped V2 contract", async () => {
  localStorage.setItem(`dmb:world-plan-local-draft:v2:${worldId}`, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: null,
    title: "Plan",
    markdown: "# Session 28\n",
    revision: null,
  }));
  const getPlanView = vi.spyOn(liveApi, "getPlanView");
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue({
    schema_version: "dmb_managed_world_plan_context_v2",
    scope_mode: "world",
    world_id: worldId,
    campaign_id: null,
    session: null,
    authoritative: false,
    generated_at: "2026-01-01T00:00:00Z",
    derived_from: ["managed_world_container"],
    timeline: [],
  });
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{
      schema_version: "dmb_world_container_record_v1",
      world_id: worldId,
      name: "Of Conks",
      source_root_relpath: "corpus/of-conks-cons-demo-markdown",
      created_at: "2026-01-01T00:00:00Z",
    }],
  });
  const record: WorldOwnedPlanRecordV2 = {
    schema_version: "dmb_world_owned_plan_record_v2",
    scope_mode: "world",
    document_id: "66a4b5e8-3557-4902-984b-1fe4f68de044",
    title: "Plan",
    campaign_id: null,
    world_id: worldId,
    target_session: null,
    kind: "plan",
    target_relpath: "out/workspace/plan/66a4b5e8-3557-4902-984b-1fe4f68de044.md",
    status: "active",
    content_status: "committed",
    revision: 3,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [],
  });
  vi.spyOn(liveApi, "createWorldOwnedPlan").mockResolvedValue({...record, revision:1, content_status:"draft"});
  vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockResolvedValue({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: record.title,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: 2,
    file_exists: false,
    writer_ok: true,
    writer_confirm_token: "prepared-world-token",
    warnings: [],
    diagnostics: [],
  });
  vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockResolvedValue({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: record.title,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: 3,
    committed_revision: 3,
    committed_record: record,
    normalized_content_sha256: "a".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record,
    markdown: "# Session 28\n",
    content_sha256: "a".repeat(64),
    file_fingerprint: "postgres",
    file_exists: false,
    loaded_revision: 3,
  });
  const view = render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  expect(await screen.findByTestId("world-owned-plan")).toBeInTheDocument();
  expect(await screen.findByRole("button", { name: "Load Adventure" })).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole("button", { name: "Bold" })).toBeEnabled());
  expect(screen.getByRole("button", { name: "Read aloud" })).toBeEnabled();
  expect(screen.getByTestId("world-owned-plan-editor")).toHaveClass("plan-surface-canvas");
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toBeInTheDocument();
  const initialLocalId = JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`) ?? "null").local_draft_id;
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", `plan-local-draft:${initialLocalId}`));
  expect(screen.getByTestId("world-plan-context-identity")).toHaveTextContent(screen.getByTestId("world-plan-publication").getAttribute("data-instance-key")!);
  fireEvent.click(screen.getByRole("button", { name: "Read aloud" }));
  await waitFor(() => expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("Read aloud"));
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  const mounted = () => (screen.getByTestId("world-owned-plan-markdown-editor")
    .querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
  const beforeSave = mounted();
  const prePromotionControls = capturedPlanControls();
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  await waitFor(() => expect(screen.getByText("Saved to this World.")).toBeInTheDocument());
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", `document:${record.document_id}`));
  expect(screen.getByTestId("world-plan-context-identity")).toHaveTextContent(screen.getByTestId("world-plan-publication").getAttribute("data-instance-key")!);
  expect(liveApi.createWorldOwnedPlan).toHaveBeenCalledWith({
    first_save_id: expect.stringMatching(/^[a-f0-9-]{36}$/),
    schema_version: "dmb_workspace_document_create_v2",
    scope_mode: "world",
    world_id: worldId,
    title: "Plan",
  });
  expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(expect.objectContaining({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
  }));
  expect(liveApi.commitWorldOwnedPlanMarkdownWrite).toHaveBeenCalledWith(expect.objectContaining({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    world_id: worldId,
    writer_confirm_token: "prepared-world-token",
  }));
  expect(getPlanView).not.toHaveBeenCalled();
  expect(liveApi.getManagedWorldPlanContext).toHaveBeenCalledWith(worldId, expect.any(AbortSignal));
  const savedJournal = readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`);
  prePromotionControls.changeTitle({ target: { value: "Stale local title" } });
  prePromotionControls.bold();
  prePromotionControls.save();
  expect(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)).toBe(savedJournal);
  expect(liveApi.createWorldOwnedPlan).toHaveBeenCalledTimes(1);
  expect(mounted() === beforeSave).toBe(true);
  vi.spyOn(beforeSave.view, "scrollToSelection").mockImplementation(() => {});
  act(() => { expect(beforeSave.commands.undo()).toBe(true); });
  expect(beforeSave.getText()).not.toContain("Read aloud");
  const undone = JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)!);
  expect(undone.document_id).toBe(record.document_id);
  expect(undone.clean).toBe(false);
  act(() => { expect(beforeSave.commands.redo()).toBe(true); });
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("Read aloud");
  const afterRedo = readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`);
  const postPromotionControls = capturedPlanControls();
  view.unmount();
  postPromotionControls.changeTitle({ target: { value: "Unmounted title" } });
  postPromotionControls.bold();
  postPromotionControls.save();
  expect(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)).toBe(afterRedo);
  expect(liveApi.createWorldOwnedPlan).toHaveBeenCalledTimes(1);
});

it("keeps a late World A create acknowledgement in A's recovery journal after navigating to World B", async () => {
  const worldA = "world-a";
  const worldB = "world-b";
  const id = "local-plan:world-a:original";
  const scope = "local_operator";
  const {composerDraftStorageKey} = await import("../agentInteraction/conversationComposerDrafts");
  const composer = composerDraftStorageKey(worldA);
  sessionStorage.setItem(composer, JSON.stringify({schema:"dmb_conversation_composer_drafts_v1", world_id:worldA,
    drafts:{["plan:dmb:prep-draft-history:"+JSON.stringify([worldA,scope,id])]:"Unsent note"}}));
  const keyA = `dmb:world-plan-local-draft:v2:${worldA}`;
  const keyB = `dmb:world-plan-local-draft:v2:${worldB}`;
  localStorage.setItem(keyA, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldA, local_draft_id:id, history_scope:scope,
    document_id: null,
    title: "A plan",
    markdown: "# World A notes\n",
    revision: null,
  }));
  localStorage.setItem(keyB, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldB,
    document_id: null,
    title: "B plan",
    markdown: "# World B notes\n",
    revision: null,
  }));
  let resolveCreate!: (record: WorldOwnedPlanRecordV2) => void;
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockImplementation(() => new Promise((resolve) => {
    resolveCreate = resolve;
  }));
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("A-scoped continuation stopped"));
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite");
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockImplementation(async (id) => managedContext(id));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [worldA, worldB].map((id) => ({
      schema_version: "dmb_world_container_record_v1" as const,
      world_id: id,
      name: id,
      source_root_relpath: `corpus/${id}`,
      created_at: "2026-01-01T00:00:00Z",
    })),
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockImplementation(async (id) => ({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: id,
    records: [],
  }));
  window.history.replaceState({prepDraft:{id,scope,worldId:worldA}}, "", `/plan?world=${worldA}`);
  const view = render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldA}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await screen.findByTestId("world-owned-plan");
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  await waitFor(() => expect(create).toHaveBeenCalledWith(expect.objectContaining({ world_id: worldA })));

  window.history.pushState({}, "", `/plan?world=${worldB}`);
  view.rerender(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldB}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue("B plan"));

  resolveCreate({...worldPlanRecord("created-in-a", worldA, 1), title:"A plan", content_status:"draft"});
  await waitFor(() => {
    const recoveredA = JSON.parse(readSelectedPlanDraft(keyA) ?? "null");
    expect(recoveredA.document_id).toBe("created-in-a");
  });
  expect(window.location.search).toBe(`?world=${worldB}`);
  expect(JSON.parse(readSelectedPlanDraft(keyB) ?? "null")).toMatchObject({
    world_id: worldB,
    document_id: null,
    markdown: "# World B notes\n",
  });
  await waitFor(() => expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ world_id: worldA })));
  expect(commit).not.toHaveBeenCalled();
  expect(JSON.parse(sessionStorage.getItem(composer)!).drafts).toEqual({"plan:created-in-a":"Unsent note"});
  vi.spyOn(liveApi,"getWorldOwnedPlanSnapshot").mockResolvedValue({
    schema_version:"dmb_workspace_document_snapshot_v2",
    record:{...worldPlanRecord("created-in-a",worldA),title:"A plan",content_status:"draft"},
    loaded_revision:1,markdown:"",content_sha256:"a".repeat(64),file_fingerprint:"postgres",file_exists:false,
  });
  act(()=>window.history.back());
  await waitFor(()=>expect(location.search).toBe(`?world=${worldA}`));
  view.rerender(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldA}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  await waitFor(()=>expect(new URLSearchParams(location.search).get("documentId")).toBe("created-in-a"));
  expect(create).toHaveBeenCalledTimes(1);
});

it("rejects a falsy recovery layout even with a matching fingerprint", async () => {
  const markdown = "Saved paragraph.\n";
  const record = mockSavedPlanForAgent(savedAgentPlanId, 8, 8, markdown);
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  const invalid = JSON.parse("false");
  const draft = JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: record.document_id, title: record.title, markdown: "Private draft.", revision: 7, edit_generation: 2,
    page_presentation: invalid, page_presentation_sha256: presentationFingerprint(invalid),
  });
  localStorage.setItem(key, draft);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  await screen.findByText(/invalid presentation object/);
  expect(localStorage.getItem(key)).toBe(draft);
});

it.each(["matching", "changed-text", "changed-title", "matching-layout", "changed-layout", "saved-layout"] as const)(
  "reopens a committed Plan with %s recovery state",
  async (variant) => {
    const hasLayout = variant.endsWith("-layout");
    const hydrate = vi.spyOn(layoutModule, "hydratePresentation");
    const markdown = hasLayout ? "Travel pace is set by the GM.\n\nSecond paragraph.\n"
      : "# Arrival\n\n> [!RULES]\n> Travel pace is set by the GM.\n";
    const record = mockSavedPlanForAgent(savedAgentPlanId, 8, 8, markdown);
    const key = `dmb:world-plan-local-draft:v2:${worldId}`;
    let savedLayoutFields = {};
    let localLayoutFields = {};
    if (hasLayout) {
      const layoutFields = (width: number) => {
        const doc = { type: "doc", content: [{ type: "pageRow", attrs: { id: "row" }, content: [
          { type: "pageSlot", attrs: { id: "left", width }, content: [
            { type: "paragraph", attrs: { pageBlockId: "first" }, content: [{ type: "text", text: "Travel pace is set by the GM." }] },
          ] },
          { type: "pageSlot", attrs: { id: "right", width: 12 - width }, content: [
            { type: "paragraph", attrs: { pageBlockId: "second" }, content: [{ type: "text", text: "Second paragraph." }] },
          ] },
        ] }] };
        const presentation = projectPresentation(doc, markdown, doc).presentation;
        expect(presentation).not.toBeNull();
        return { page_presentation: presentation, page_presentation_sha256: presentationFingerprint(presentation) };
      };
      savedLayoutFields = layoutFields(7);
      localLayoutFields = layoutFields(variant === "changed-layout" ? 6 : 7);
      const snapshot = await liveApi.getWorldOwnedPlanSnapshot(record.document_id);
      vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({ ...snapshot, ...savedLayoutFields });
    }
    const localMarkdown = variant === "changed-text" ? markdown + "\nPrivate unsaved note.\n" : markdown;
    const localTitle = variant === "changed-title" ? "Unsaved Plan title" : record.title;
    if (variant !== "saved-layout") localStorage.setItem(key, JSON.stringify({
      schema_version: "dmb_plan_promotion_recovery_v2",
      scope_mode: "world",
      world_id: worldId,
      document_id: record.document_id,
      title: localTitle,
      markdown: localMarkdown,
      revision: 7,
      edit_generation: 2,
      ...localLayoutFields,
    }));
    const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
    const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
    render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    await waitFor(() => expect(surface).toHaveTextContent("Travel pace is set by the GM."));
    const conflict = screen.queryByRole("button", { name: "Use saved Plan version" });
    const calls = hydrate.mock.calls.length;
    hydrate.mockRestore();
    expect(calls).toBe(variant === "saved-layout" ? 1 : hasLayout ? 2 : 0);
    if (variant === "saved-layout") {
      expect(conflict).not.toBeInTheDocument();
    } else if (variant === "matching" || variant === "matching-layout") {
      expect(conflict).not.toBeInTheDocument();
      expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({ revision: 8, markdown, ...savedLayoutFields });
    } else {
      expect(conflict).toBeInTheDocument();
      expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({ revision: 7, title: localTitle, markdown: localMarkdown, ...localLayoutFields });
    }
    expect(prepare).not.toHaveBeenCalled();
  },
);

it("persists the prepared revision before commit and retries against that exact revision", async () => {
  const documentId = "prepared-revision-plan";
  const record = worldPlanRecord(documentId, worldId, 1);
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    title: "Plan",
    markdown: "# Intended plan\n",
    revision: 1,
  }));
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockResolvedValue(record);
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{
      schema_version: "dmb_world_container_record_v1",
      world_id: worldId,
      name: "Of Conks",
      source_root_relpath: "corpus/of-conks-cons-demo-markdown",
      created_at: "2026-01-01T00:00:00Z",
    }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [record],
  });
  let snapshotCalls = 0;
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockImplementation(async () => {
    snapshotCalls += 1;
    const revision = snapshotCalls === 1 ? 1 : 2;
    return {
      schema_version: "dmb_workspace_document_snapshot_v2",
      record: { ...record, revision },
      markdown: revision === 2 ? "# Intended plan\n" : "# Original\n",
      content_sha256: "a".repeat(64),
      file_fingerprint: "postgres",
      file_exists: false,
      loaded_revision: revision,
    };
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanCommittedRevision").mockResolvedValue({
    schema_version: "dmb_workspace_committed_revision_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    kind: "plan",
    campaign_id: null,
    title: "Plan",
    status: "active",
    object_revision: 1,
    work_revision_id: "revision-1",
    revision_n: 1,
    markdown: "# Original\n",
    content_sha256: "a".repeat(64),
    has_divergent_working_copy: true,
    target_relpath: record.target_relpath,
  });
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async (request) => ({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    title: "Plan",
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: request.expected_revision + 1,
    file_exists: false,
    writer_ok: true,
    writer_confirm_token: `token-${request.expected_revision + 1}`,
    warnings: [],
    diagnostics: [],
  }));
  let resolveCommit!: (value: Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>) => void;
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite")
    .mockRejectedValueOnce(new Error("commit response failed"))
    .mockImplementationOnce(() => new Promise((resolve) => { resolveCommit = resolve; }));
  const commitReceipt = {
      schema_version: "dmb_tiptap_markdown_write_commit_v2",
      scope_mode: "world",
      world_id: worldId,
      document_id: documentId,
      title: "Plan",
      target_relpath: record.target_relpath!,
      target_display_path: record.target_relpath!,
      registry_revision: 4,
      committed_revision: 3,
      committed_record: { ...record, revision: 3 },
      normalized_content_sha256: "b".repeat(64),
      writer_ok: true,
      writer_phase: "commit",
      diagnostics: [],
  } satisfies Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>;
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}`);
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${documentId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await screen.findByTestId("world-owned-plan");
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  await screen.findByText("commit response failed");
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({
    revision: 2,
    pending_write: { phase: "commit", base_revision: 1, prepared_revision: 2 },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  await waitFor(() => expect(commit).toHaveBeenCalledTimes(2));
  fireEvent.change(screen.getByLabelText("Adventure title"), { target: { value: "Newer title edit" } });
  const journalWhileCommitPending = JSON.parse(readSelectedPlanDraft(key) ?? "null");
  expect(journalWhileCommitPending.title).toBe("Newer title edit");
  resolveCommit(commitReceipt);
  await screen.findByText("Saved to this World.");
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({
    title: "Newer title edit",
    pending_write: null,
  });
  expect(prepare.mock.calls.map(([request]) => request.expected_revision)).toEqual([1, 2]);
  expect(commit.mock.calls.map(([request]) => request.expected_revision)).toEqual([2, 3]);
});

it.each(["conflict","delayed","storage blocked","saved elsewhere"])("retains the Plan allocation across reload after a lost response (%s)", async outcome => {
  localStorage.setItem(`dmb:world-plan-local-draft:v2:${worldId}`, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: null,
    title: "Plan",
    markdown: "# Plan\n",
    revision: null,
  }));
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockRejectedValue(new TypeError("network lost"));
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{
      schema_version: "dmb_world_container_record_v1",
      world_id: worldId,
      name: "Of Conks",
      source_root_relpath: "corpus/of-conks-cons-demo-markdown",
      created_at: "2026-01-01T00:00:00Z",
    }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [worldPlanRecord("different",worldId)],
  });
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  const page = render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await screen.findByTestId("world-owned-plan");
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  if (outcome === "saved elsewhere") {
    const key = worldPlanLocalDraftKey(worldId);
    const draft = JSON.parse(readSelectedPlanDraft(key)!);
    const saved = JSON.stringify({...draft, document_id:"other-tab",revision:1});
    localStorage.setItem(planDocumentDraftKey(key,"other-tab"),saved);
    localStorage.setItem(key,"plan:other-tab");
    fireEvent.change(screen.getByLabelText("Adventure title"),{target:{value:"Stale edit"}});
    await screen.findByText(/Copy your new changes/);
    expect(readSelectedPlanDraft(key)).toBe(saved);
    expect(create).not.toHaveBeenCalled();
    return;
  }
  if (outcome === "storage blocked") {
    const writes = vi.spyOn(Storage.prototype,"setItem").mockImplementation(()=>{throw new Error("Storage blocked");});
    try {
      fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
      await screen.findByText(/could not retain a safe retry/);
      expect(create).not.toHaveBeenCalled();
    } finally { writes.mockRestore(); }
    return;
  }
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  await screen.findByText(/network lost/);
  expect(create).toHaveBeenCalledTimes(2);
  const first = create.mock.calls[0][0];
  expect(first.first_save_id).toMatch(/^[a-f0-9-]{36}$/);
  expect(create.mock.calls[1][0]).toEqual(first);
  await chooseAdventure("different");
  await screen.findByText(/Retry this Plan’s first save/);
  page.unmount();
  let resolve!: (record:WorldOwnedPlanRecordV2)=>void;
  const delayed = new Promise<WorldOwnedPlanRecordV2>(done=>{resolve=done;});
  const prepare = vi.spyOn(liveApi,"prepareTiptapMarkdownWrite").mockRejectedValue(new Error("stop after prepare"));
  if (outcome === "delayed") create.mockReturnValue(delayed);
  else create.mockRejectedValue(new liveApi.LiveApiError("Already changed",409));
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  await screen.findByTestId("world-owned-plan");
  fireEvent.click(await screen.findByRole("button", {name:"Save Adventure"}));
  await waitFor(()=>expect(create).toHaveBeenCalledTimes(3));
  if (outcome === "delayed") {
    fireEvent.change(screen.getByLabelText("Adventure title"), {target:{value:"Newer title"}});
    await act(async()=>{resolve({...worldPlanRecord("bound",worldId), content_status:"draft"});await delayed;});
    expect(screen.getByLabelText("Adventure title")).toHaveValue("Newer title");
    expect(prepare).not.toHaveBeenCalled();
    expect(new URLSearchParams(location.search).get("documentId")).toBe("bound");
    fireEvent.click(screen.getByRole("button",{name:"Save Adventure"}));
    await waitFor(()=>expect(prepare).toHaveBeenCalledWith(expect.objectContaining({title:"Newer title",document_id:"bound"})));
  } else {
    await screen.findByText(/Already changed/);
    const key = worldPlanLocalDraftKey(worldId);
    expect(JSON.parse(readSelectedPlanDraft(key)!).uncertain_create_draft.markdown).toBe("# Plan\n");
    fireEvent.click(screen.getByRole("button",{name:"Discard recovered draft"}));
    await screen.findByText("Recovered draft discarded.");
    expect(JSON.parse(readSelectedPlanDraft(key)!).first_save).toBeUndefined();
    expect(prepare).not.toHaveBeenCalled();
  }
  expect(create).toHaveBeenCalledTimes(3);
  expect(create.mock.calls[2][0]).toEqual(first);
});

it("quarantines lost-create text until explicit Plan binding, then saves and reopens without another create", async () => {
  const documentId = "created-but-unacknowledged";
  const record = worldPlanRecord(documentId, worldId, 1);
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: null,
    title: "Plan",
    markdown: "# Plan\n",
    revision: null,
    create_uncertain: true,
    uncertain_create_draft: {title:"Plan", markdown:"# Plan\n", edit_generation:0, bound_document_id:null},
  }));
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockRejectedValue(new Error("response lost after server create"));
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{
      schema_version: "dmb_world_container_record_v1",
      world_id: worldId,
      name: "Of Conks",
      source_root_relpath: "corpus/of-conks-cons-demo-markdown",
      created_at: "2026-01-01T00:00:00Z",
    }],
  });
  const inventory = vi.spyOn(liveApi, "listWorldOwnedPlans")
    .mockResolvedValue({ schema_version: "dmb_workspace_document_registry_v2", scope_mode: "world", world_id: worldId, records: [record] });
  let snapshotCalls = 0;
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockImplementation(async () => {
    snapshotCalls += 1;
    const committed = snapshotCalls > 1;
    const revision = committed ? 5 : 1;
    return {
      schema_version: "dmb_workspace_document_snapshot_v2",
      record: { ...record, revision },
      markdown: committed ? "# Plan\n" : "",
      content_sha256: "a".repeat(64),
      file_fingerprint: "postgres",
      file_exists: committed,
      loaded_revision: revision,
    };
  });
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockResolvedValue(record);
  vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async (request) => ({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    title: request.title!,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: request.expected_revision + 1,
    file_exists: false,
    writer_ok: true,
    writer_confirm_token: `recovered-draft-token-${request.expected_revision + 1}`,
    warnings: [],
    diagnostics: [],
  }));
  let resolveFirstCommit!: (value: Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>) => void;
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite")
    .mockImplementationOnce(() => new Promise((resolve) => { resolveFirstCommit = resolve; }))
    .mockResolvedValueOnce({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    title: "Edited during commit",
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: 5,
    committed_revision: 2,
    committed_record: { ...record, title: "Edited during commit", revision: 5, content_status: "committed" },
    normalized_content_sha256: "a".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  });
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  const page = render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await screen.findByTestId("world-owned-plan");
  await screen.findByText(/Buddy could not verify this first save/);
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null").uncertain_create_draft.markdown).toBe("# Plan\n");

  expect(inventory).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Refresh Saved Adventures" }));
  await screen.findByText(/Saved Plans refreshed/);
  await chooseAdventure(documentId);
  expect(inventory).toHaveBeenCalledExactlyOnceWith(worldId);
  const restoreButton = await screen.findByRole("button", { name: "Restore recovered draft into this Plan" });
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({
    document_id: documentId,
    markdown: "",
    uncertain_create_draft: { markdown: "# Plan\n", bound_document_id: null },
  });
  fireEvent.click(restoreButton);
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({
    document_id: documentId,
    markdown: "# Plan\n",
    uncertain_create_draft: { markdown: "# Plan\n", bound_document_id: documentId },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  await waitFor(() => expect(commit).toHaveBeenCalledTimes(1));
  fireEvent.change(screen.getByLabelText("Adventure title"), { target: { value: "Edited during commit" } });
  const newerRecovery = JSON.parse(readSelectedPlanDraft(key) ?? "null").uncertain_create_draft;
  expect(newerRecovery).toMatchObject({
    bound_document_id: documentId,
    title: "Edited during commit",
    markdown: "# Plan\n",
  });
  const firstReceipt = {
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    title: "Plan",
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: 3,
    committed_revision: 1,
    committed_record: { ...record, revision: 3, content_status: "committed" },
    normalized_content_sha256: "a".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  } satisfies Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>;
  resolveFirstCommit(firstReceipt);
  await screen.findByText("Saved to this World.");
  expect(create).not.toHaveBeenCalled();
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({
    document_id: documentId,
    markdown: "# Plan\n",
    uncertain_create_draft: { title: "Edited during commit", bound_document_id: documentId },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  await waitFor(() => expect(commit).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(JSON.parse(readSelectedPlanDraft(key) ?? "null").uncertain_create_draft).toBeNull());

  page.unmount();
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${documentId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await screen.findByTestId("world-owned-plan");
  await waitFor(() => expect(screen.getByTestId("world-owned-plan-editor").textContent).toContain("Plan"));
  expect(create).not.toHaveBeenCalled();
});

it("preserves a quarantined draft when opening an unrelated existing Plan", async () => {
  const unrelatedId = "unrelated-saved-plan";
  const unrelated = worldPlanRecord(unrelatedId, worldId, 4);
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: null,
    title: "Recovered draft",
    markdown: "# Keep these notes\n",
    revision: null,
    create_uncertain: true,
    uncertain_create_draft: {title:"Recovered draft", markdown:"# Keep these notes\n", edit_generation:0, bound_document_id:null},
  }));
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockRejectedValue(new Error("response lost"));
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{ schema_version: "dmb_world_container_record_v1", world_id: worldId, name: "Of Conks", source_root_relpath: "corpus/of-conks-cons-demo-markdown", created_at: "2026-01-01T00:00:00Z" }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [unrelated],
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record: unrelated,
    markdown: "# Other Plan\n",
    content_sha256: "b".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: 4,
  });
  vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockResolvedValue({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: unrelatedId,
    title: unrelated.title,
    target_relpath: unrelated.target_relpath!,
    target_display_path: unrelated.target_relpath!,
    registry_revision: 5,
    file_exists: true,
    writer_ok: true,
    writer_confirm_token: "unrelated-save-token",
    warnings: [],
    diagnostics: [],
  });
  vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockResolvedValue({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: unrelatedId,
    title: unrelated.title,
    target_relpath: unrelated.target_relpath!,
    target_display_path: unrelated.target_relpath!,
    registry_revision: 6,
    committed_revision: 2,
    committed_record: { ...unrelated, revision: 6, content_status: "committed" },
    normalized_content_sha256: "c".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  });
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await screen.findByTestId("world-owned-plan");
  await screen.findByText(/Buddy could not verify this first save/);
  const pendingRecovery = JSON.parse(readSelectedPlanDraft(key) ?? "null");
  pendingRecovery.uncertain_create_draft.bound_document_id = "recovery-plan-a";
  localStorage.setItem(key, JSON.stringify(pendingRecovery));
  await chooseAdventure(unrelatedId);
  await screen.findByRole("button", { name: "Restore recovered draft into this Plan" });
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({
    document_id: unrelatedId,
    markdown: "# Other Plan\n",
    uncertain_create_draft: { markdown: "# Keep these notes\n", bound_document_id: "recovery-plan-a" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  await screen.findByText("Saved to this World.");
  expect(create).not.toHaveBeenCalled();
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null").uncertain_create_draft).toMatchObject({
    markdown: "# Keep these notes\n",
    bound_document_id: "recovery-plan-a",
  });
});

it("adopts the verified title after losing a blank-title commit response", async () => {
  const record = mockSavedPlanForAgent();
  record.title = "Plan";
  const read = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision);
  const receipt = await read(record.document_id);
  read.mockClear().mockResolvedValue({...receipt, title: record.title, has_divergent_working_copy: false});
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: record.document_id, title: "", markdown: savedAgentPlanText,
    revision: 6, edit_generation: 1, pending_write: {
      phase: "commit", base_revision: 5, prepared_revision: 6,
      base_markdown: "# Before\n", markdown: savedAgentPlanText, edit_generation: 1,
      title: record.title, base_title: record.title,
    },
  }));
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const retry = await screen.findByRole("button", { name: "Retry save" });
  const writes = vi.spyOn(Storage.prototype, "setItem");
  fireEvent.click(retry);
  await screen.findByText("Saved to this World.");
  expect(screen.getByLabelText("Adventure title")).toHaveValue(record.title);
  expect(JSON.parse(readSelectedPlanDraft(key)!)).toMatchObject({title: record.title, pending_write: null});
  const documentWrites = writes.mock.calls.filter(([name]) => name === planDocumentDraftKey(key, record.document_id));
  writes.mockRestore();
  expect(documentWrites).toHaveLength(1);
  expect(prepare).not.toHaveBeenCalled();
});

it.each(["server draft", "new revision", "new working copy", "different digest"] as const)(
  "preserves a pending save when a %s supersedes its evidence", async mode => {
    const record = mockSavedPlanForAgent();
    const key = `dmb:world-plan-local-draft:v2:${worldId}`;
    const pending = { phase: "commit", base_revision: 5, prepared_revision: 6,
      base_markdown: "# Before\n", markdown: savedAgentPlanText, edit_generation: 1,
      title: record.title, base_title: record.title };
    localStorage.setItem(key, JSON.stringify({
      schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
      document_id: record.document_id, title: record.title, markdown: savedAgentPlanText,
      revision: 6, edit_generation: 1, pending_write: pending,
    }));
    if (mode === "server draft") {
      vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({
        schema_version: "dmb_workspace_document_snapshot_v2", record: { ...record, content_status: "draft", revision: 8 },
        markdown: "# Another editor's draft\n", content_sha256: "a".repeat(64),
        file_fingerprint: "postgres", file_exists: false, loaded_revision: 8,
      });
    }
    const read = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision);
    const prior = await read(record.document_id);
    read.mockClear().mockResolvedValue({
      ...prior, object_revision: mode === "new revision" || mode === "server draft" ? 8 : 7,
      has_divergent_working_copy: mode === "server draft" || mode === "new working copy",
      content_sha256: mode === "different digest" ? "c".repeat(64) : prior.content_sha256,
    });
    const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
    const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite");
    render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
    fireEvent.click(await screen.findByRole("button", { name: "Retry save" }));
    await screen.findByText(/previous save outcome cannot be proven|changed while checking the previous save/i);
    expect(read).toHaveBeenCalledTimes(mode === "server draft" ? 0 : 1);
    expect(prepare).not.toHaveBeenCalled();
    expect(commit).not.toHaveBeenCalled();
    expect(JSON.parse(readSelectedPlanDraft(key)!)).toMatchObject({ markdown: savedAgentPlanText, pending_write: pending });
  },
);

it("keeps an unbound recovery through a reconciled commit for another Plan", async () => {
  const documentId = "ordinary-plan-b";
  const record = { ...worldPlanRecord(documentId, worldId, 2), title: "Other Plan" };
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    title: "Other Plan",
    markdown: "# Other Plan\n",
    revision: 2,
    edit_generation: 5,
    pending_write: {
      phase: "commit",
      base_revision: 1,
      prepared_revision: 2,
      base_markdown: "# Previous\n",
      markdown: "# Other Plan\n",
      edit_generation: 5,
    },
    uncertain_create_draft: {
      title: "Recovered notes",
      markdown: "# Keep these notes\n",
      edit_generation: 3,
      bound_document_id: null,
    },
  }));
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan");
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockResolvedValue(record);
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{ schema_version: "dmb_world_container_record_v1", world_id: worldId, name: "Of Conks", source_root_relpath: "corpus/of-conks-cons-demo-markdown", created_at: "2026-01-01T00:00:00Z" }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [record],
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record,
    markdown: "# Other Plan\n",
    content_sha256: "a".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: 2,
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanCommittedRevision").mockResolvedValue({
    schema_version: "dmb_workspace_committed_revision_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    kind: "plan",
    campaign_id: null,
    title: "Other Plan",
    status: "active",
    object_revision: 2,
    work_revision_id: "revision-b2",
    revision_n: 2,
    markdown: "# Other Plan\n",
    content_sha256: "a".repeat(64),
    has_divergent_working_copy: false,
    target_relpath: record.target_relpath,
  });
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}`);
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${documentId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await screen.findByTestId("world-owned-plan");
  await waitFor(() => expect(screen.getByRole("button", { name: "Retry save" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Retry save" }));
  await screen.findByText("Saved to this World.");
  expect(create).not.toHaveBeenCalled();
  expect(liveApi.getWorldOwnedPlanCommittedRevision).toHaveBeenCalledWith(documentId);
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({
    pending_write: null,
    uncertain_create_draft: {
      markdown: "# Keep these notes\n",
      bound_document_id: null,
    },
  });
});

it("does not bind an unbound recovery to the empty-ID blank Plan while editing it", async () => {
  const documentId = "saved-plan-for-blank-transition";
  const record = worldPlanRecord(documentId, worldId, 4);
  record.title = "Saved Plan";
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    title: "Saved Plan",
    markdown: "# Saved Plan\n",
    revision: 4,
    edit_generation: 2,
    create_uncertain: false,
    uncertain_create_draft: {
      title: "Recovered notes",
      markdown: "# Keep these notes\n",
      edit_generation: 1,
      bound_document_id: null,
    },
  }));
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockResolvedValue(record);
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{ schema_version: "dmb_world_container_record_v1", world_id: worldId, name: "Of Conks", source_root_relpath: "corpus/of-conks-cons-demo-markdown", created_at: "2026-01-01T00:00:00Z" }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [record],
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record,
    markdown: "# Saved Plan\n",
    content_sha256: "a".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: 4,
  });
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}`);
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${documentId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await screen.findByTestId("world-owned-plan");
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
  fireEvent.change(screen.getByLabelText("Adventure title"), { target: { value: "New blank edit" } });
  expect(JSON.parse(readSelectedPlanDraft(key) ?? "null")).toMatchObject({
    document_id: null,
    title: "New blank edit",
    uncertain_create_draft: {
      title: "Recovered notes",
      markdown: "# Keep these notes\n",
      bound_document_id: null,
    },
  });
  expect(screen.getByRole("button", { name: "Save Adventure" })).toBeDisabled();
});

it("preserves a blank recovery journal and keeps Plan actions locked after context failure", async () => {
  const documentId = "plan-b-context-retry";
  const draftKey = `dmb:world-plan-local-draft:v2:${worldId}`;
  const journal = {
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: null,
    title: "Plan A working draft",
    markdown: "# A private draft\n",
    revision: null,
    edit_generation: 9,
    create_uncertain: true,
    uncertain_create_draft: {
      title: "Uncertain create recovery",
      markdown: "# Keep this separate\n",
      edit_generation: 9,
      bound_document_id: null,
    },
  };
  const originalJournal = JSON.stringify(journal);
  localStorage.setItem(draftKey, originalJournal);
  const record = worldPlanRecord(documentId, worldId, 3);
  record.title = "Plan B";
  const planSnapshot = {
    schema_version: "dmb_workspace_document_snapshot_v2" as const,
    record,
    markdown: "# B saved body\n",
    content_sha256: "b".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: 3,
  };
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}`);
  const getContext = vi.spyOn(liveApi, "getManagedWorldPlanContext")
    .mockRejectedValueOnce(new Error("Context unavailable"))
    .mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockResolvedValue(record);
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{ schema_version: "dmb_world_container_record_v1", world_id: worldId, name: "Of Conks", source_root_relpath: "corpus/of-conks-cons-demo-markdown", created_at: "2026-01-01T00:00:00Z" }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [record],
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockResolvedValue(planSnapshot);

  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${documentId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByText("Context unavailable")).toBeInTheDocument();
  expect(readSelectedPlanDraft(draftKey)).toBe(originalJournal);
  expect(screen.queryByText("A private draft")).not.toBeInTheDocument();
  const editor = screen.getByTestId("world-owned-plan-markdown-editor").querySelector("[contenteditable]");
  expect(editor).not.toBeNull();
  expect(editor).toHaveAttribute("contenteditable", "false");
  expect(screen.queryByRole("button", { name: "Save Adventure" })).not.toBeInTheDocument();
  expect(screen.getByLabelText("Load Adventure")).toBeDisabled();
  expect(screen.getByRole("button", { name: "New Adventure" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Restore recovered draft into this Plan" })).toBeDisabled();
  const discardButtons = screen.getAllByRole("button", { name: "Discard recovered draft" });
  expect(discardButtons.length).toBeGreaterThan(0);
  for (const button of discardButtons) expect(button).toBeDisabled();
  const retry = screen.getByRole("button", { name: "Retry Plan load" });
  expect(retry).toBeEnabled();

  fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
  fireEvent.click(screen.getByRole("button", { name: "Restore recovered draft into this Plan" }));
  fireEvent.click(discardButtons[0]);
  expect(readSelectedPlanDraft(draftKey)).toBe(originalJournal);

  fireEvent.click(retry);
  await screen.findByText("B saved body");
  expect(getContext).toHaveBeenCalledTimes(2);
  expect(screen.queryByText("A private draft")).not.toBeInTheDocument();
  expect(screen.getByLabelText("Load Adventure")).toBeEnabled();
});

it("keeps another Plan's draft out of a failed document load and retries without changing its journal", async () => {
  const firstId = "plan-a-document-retry";
  const documentId = "plan-b-document-retry";
  const draftKey = `dmb:world-plan-local-draft:v2:${worldId}`;
  const originalJournal = JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: firstId,
    local_draft_id: `local-plan:${worldId}:draft-a`,
    title: "Plan A private title",
    markdown: "# A private draft body\n",
    revision: 2,
    edit_generation: 7,
    pending_write: {
      phase: "commit",
      base_revision: 2,
      prepared_revision: 3,
      base_markdown: "# A saved body\n",
      markdown: "# A private draft body\n",
      edit_generation: 7,
    },
  });
  localStorage.setItem(draftKey, originalJournal);
  const record = worldPlanRecord(documentId, worldId, 4);
  record.title = "Plan B";
  const planSnapshot = {
    schema_version: "dmb_workspace_document_snapshot_v2" as const,
    record,
    markdown: "# B saved body\n",
    content_sha256: "c".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: 4,
  };
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}`);
  const getContext = vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockResolvedValue(record);
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{ schema_version: "dmb_world_container_record_v1", world_id: worldId, name: "Of Conks", source_root_relpath: "corpus/of-conks-cons-demo-markdown", created_at: "2026-01-01T00:00:00Z" }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [worldPlanRecord(firstId, worldId, 2), record],
  });
  const getSnapshot = vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot")
    .mockRejectedValueOnce(new Error("Plan B snapshot unavailable"))
    .mockResolvedValue(planSnapshot);

  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${documentId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );

  expect(await screen.findByText("Plan B snapshot unavailable")).toBeInTheDocument();
  expect(readSelectedPlanDraft(draftKey)).toBe(originalJournal);
  expect(screen.queryByText("A private draft body")).not.toBeInTheDocument();
  expect(screen.queryByText("Plan A private title")).not.toBeInTheDocument();
  expect(screen.getByLabelText("Load Adventure")).toBeDisabled();
  expect(screen.getByRole("button", { name: "New Adventure" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Retry Plan load" })).toBeEnabled();

  fireEvent.click(screen.getByRole("button", { name: "Retry Plan load" }));
  await screen.findByText("B saved body");
  expect(readSelectedPlanDraft(draftKey)).not.toBe(originalJournal);
  expect(JSON.parse(localStorage.getItem(planDocumentDraftKey(draftKey, firstId))!)).toMatchObject(JSON.parse(originalJournal));
  expect(getContext).toHaveBeenCalledTimes(2);
  expect(getSnapshot).toHaveBeenCalledTimes(2);
  expect(screen.queryByText("A private draft body")).not.toBeInTheDocument();
});

it("retires outgoing Plan editing and canvas identity through pending and failed saved-document loads", async () => {
  const firstId = "plan-a";
  const secondId = "plan-b";
  const draftKey = `dmb:world-plan-local-draft:v2:${worldId}`;
  const firstRecord = worldPlanRecord(firstId, worldId, 2);
  const secondRecord = worldPlanRecord(secondId, worldId, 7);
  localStorage.setItem(draftKey, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: firstId,
    title: "Plan",
    markdown: "# A saved body\n",
    revision: 2,
    edit_generation: 4,
  }));
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockImplementation(async (id) =>
    id === secondId ? secondRecord : firstRecord);
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{ schema_version: "dmb_world_container_record_v1", world_id: worldId, name: "Of Conks", source_root_relpath: "corpus/of-conks-cons-demo-markdown", created_at: "2026-01-01T00:00:00Z" }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [firstRecord, secondRecord],
  });
  let resolveSecond!: (snapshot: Awaited<ReturnType<typeof liveApi.getWorldOwnedPlanSnapshot>>) => void;
  const pendingSecond = new Promise<Awaited<ReturnType<typeof liveApi.getWorldOwnedPlanSnapshot>>>((resolve) => {
    resolveSecond = resolve;
  });
  const snapshot = (record: WorldOwnedPlanRecordV2, markdown: string) => ({
    schema_version: "dmb_workspace_document_snapshot_v2" as const,
    record,
    markdown,
    content_sha256: "a".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: record.revision,
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockImplementation(async (id) =>
    id === secondId ? pendingSecond : snapshot(firstRecord, "# A saved body\n"));

  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${firstId}`);
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${firstId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", `document:${firstId}`));
  const firstIdentity = screen.getByTestId("world-plan-publication").getAttribute("data-instance-key");
  const outgoingTitle = screen.getByLabelText("Adventure title");
  const outgoingControls = capturedPlanControls();
  const outgoingEditor = screen.getByTestId("world-owned-plan-markdown-editor").querySelector("[contenteditable]");
  expect(outgoingEditor).not.toBeNull();
  expect(outgoingEditor).toHaveAttribute("contenteditable", "true");
  await chooseAdventure(secondId);
  expect(outgoingEditor).toHaveAttribute("contenteditable", "false");
  await waitFor(() => expect(screen.getByText("Loading World Plan…")).toBeInTheDocument());
  expect(screen.getByText("Loading World Plan…")).toBeVisible();
  expect(outgoingEditor).not.toBeVisible();
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", "none"));
  expect(screen.getByTestId("world-plan-context-identity")).toHaveTextContent(firstIdentity!);
  expect(screen.queryByLabelText("Adventure title")).not.toBeInTheDocument();
  fireEvent.change(outgoingTitle, { target: { value: "Wrong destination" } });
  outgoingControls.changeTitle({ target: { value: "Wrong callback title" } });
  outgoingControls.bold();
  outgoingControls.save();
  fireEvent.input(outgoingEditor!, { target: { textContent: "Wrong destination body" } });
  expect(JSON.parse(readSelectedPlanDraft(draftKey) ?? "null")).toMatchObject({
    document_id: firstId,
    title: "Plan",
    markdown: "# A saved body\n",
  });
  resolveSecond(snapshot(secondRecord, "# B saved body\n"));
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  await waitFor(() => expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("B saved body"));
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toBeVisible();
  expect(screen.getByTestId("world-owned-plan-markdown-editor").querySelector("[contenteditable]")).not.toBe(outgoingEditor);
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", `document:${secondId}`));
  expect(screen.getByTestId("world-plan-context-identity")).toHaveTextContent(screen.getByTestId("world-plan-publication").getAttribute("data-instance-key")!);
  const secondIdentity = screen.getByTestId("world-plan-context-identity").textContent;
  expect(screen.getByLabelText("Adventure title")).toHaveValue("Plan");
  expect(JSON.parse(readSelectedPlanDraft(draftKey) ?? "null")).toMatchObject({
    document_id: secondId,
    markdown: "# B saved body\n",
    revision: 7,
  });
  const secondJournal = readSelectedPlanDraft(draftKey);
  outgoingControls.changeTitle({ target: { value: "Wrong loaded title" } });
  outgoingControls.bold();
  outgoingControls.save();
  expect(readSelectedPlanDraft(draftKey)).toBe(secondJournal);
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockRejectedValueOnce(new Error("Snapshot unavailable"));
  await chooseAdventure(firstId);
  await waitFor(() => expect(screen.getByText("Snapshot unavailable")).toBeInTheDocument());
  expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", "none");
  expect(screen.getByTestId("world-plan-context-identity")).toHaveTextContent(secondIdentity!);
  expect(screen.getByTestId("world-plan-context-identity")).not.toHaveTextContent(firstIdentity!);
  expect(screen.getByLabelText("Load Adventure")).toHaveValue(secondId);
  expect(screen.getByLabelText("Load Adventure")).toBeDisabled();
  expect(screen.queryByLabelText("Adventure title")).not.toBeInTheDocument();
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).not.toBeVisible();
  expect(screen.getByRole("button", { name: "Retry Plan load" })).toBeVisible();
  expect(screen.getByRole("button", { name: "Retry Plan load" })).toBeEnabled();

  fireEvent.click(screen.getByRole("button", { name: "Retry Plan load" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  expect(screen.getByLabelText("Load Adventure")).toHaveValue(firstId);
  expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", `document:${firstId}`);
});

it("migrates a legacy blank World draft to one stable canvas and context identity", async () => {
  const draftKey = `dmb:world-plan-local-draft:v2:${worldId}`;
  const recovery = { title: "Recovered", markdown: "# Recovery\n", edit_generation: 3, bound_document_id: null };
  const pendingWrite = { phase: "prepare", base_revision: 1, prepared_revision: null, base_markdown: "# Old\n", markdown: "# New\n", edit_generation: 2 };
  localStorage.setItem(draftKey, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: null,
    title: "Legacy draft",
    markdown: "# Keep my text\n",
    revision: null,
    edit_generation: 4,
    create_uncertain: false,
    uncertain_create_draft: recovery,
    pending_write: pendingWrite,
  }));
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue(managedContext(worldId));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{ schema_version: "dmb_world_container_record_v1", world_id: worldId, name: "Of Conks", source_root_relpath: "corpus/of-conks-cons-demo-markdown", created_at: "2026-01-01T00:00:00Z" }],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [],
  });
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  const mount = () => render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const first = mount();
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).not.toHaveAttribute("data-work-object", "none"));
  const migrated = JSON.parse(readSelectedPlanDraft(draftKey) ?? "null");
  expect(migrated).toMatchObject({
    document_id: null,
    title: "Legacy draft",
    markdown: "# Keep my text\n",
    uncertain_create_draft: recovery,
    pending_write: pendingWrite,
  });
  expect(migrated.edit_generation).toBe(4);
  expect(migrated.local_draft_id).toMatch(new RegExp(`^local-plan:${worldId}:`));
  const firstKey = screen.getByTestId("world-plan-publication").getAttribute("data-instance-key");
  expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", `plan-local-draft:${migrated.local_draft_id}`);
  await waitFor(() => expect(screen.getByTestId("world-plan-context-identity")).toHaveTextContent(firstKey!));
  fireEvent.change(screen.getByLabelText("Adventure title"), { target: { value: "Renamed local draft" } });
  expect(JSON.parse(readSelectedPlanDraft(draftKey) ?? "null")).toMatchObject({
    local_draft_id: migrated.local_draft_id,
    title: "Renamed local draft",
    uncertain_create_draft: recovery,
    pending_write: pendingWrite,
  });
  first.unmount();

  mount();
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-instance-key", firstKey));
  expect(JSON.parse(readSelectedPlanDraft(draftKey) ?? "null").local_draft_id).toBe(migrated.local_draft_id);
  const retiredBlankControls = capturedPlanControls();
  fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
  await waitFor(() => expect(JSON.parse(readSelectedPlanDraft(draftKey) ?? "null").local_draft_id).not.toBe(migrated.local_draft_id));
  const newDraft = JSON.parse(readSelectedPlanDraft(draftKey) ?? "null");
  expect(newDraft.local_draft_id).toMatch(new RegExp(`^local-plan:${worldId}:`));
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", `plan-local-draft:${newDraft.local_draft_id}`));
  expect(screen.getByTestId("world-plan-context-identity")).not.toHaveTextContent(firstKey!);
  const blankJournal = readSelectedPlanDraft(draftKey);
  retiredBlankControls.changeTitle({ target: { value: "Old blank title" } });
  retiredBlankControls.bold();
  retiredBlankControls.save();
  expect(readSelectedPlanDraft(draftKey)).toBe(blankJournal);
});

it("replaces World Plan identity by World and releases the canvas on unmount", async () => {
  const secondWorld = "world-b";
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockImplementation(async (id) => managedContext(id));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [worldId, secondWorld].map((id) => ({
      schema_version: "dmb_world_container_record_v1" as const,
      world_id: id,
      name: id,
      source_root_relpath: `corpus/${id}`,
      created_at: "2026-01-01T00:00:00Z",
    })),
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockImplementation(async (id) => ({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: id,
    records: [],
  }));
  function Harness({ world, show = true }: { world: string; show?: boolean }) {
    return (
      <AgentInteractionProvider>
        {show ? (
          <SelectedWorldProvider key={world} locationSnapshot={`/plan?world=${world}`}>
            <PlanSurfacePage />
          </SelectedWorldProvider>
        ) : null}
        <PublicationProbe />
      </AgentInteractionProvider>
    );
  }
  const { rerender } = render(<Harness world={worldId} />);
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).not.toHaveAttribute("data-work-object", "none"));
  const firstWorkObject = screen.getByTestId("world-plan-publication").getAttribute("data-work-object");
  const firstIdentity = screen.getByTestId("world-plan-publication").getAttribute("data-instance-key");
  expect(firstWorkObject).toContain(`local-plan:${worldId}:`);
  const worldAKey = `dmb:world-plan-local-draft:v2:${worldId}`;
  const worldAJournal = readSelectedPlanDraft(worldAKey);
  const worldAControls = capturedPlanControls();
  rerender(<Harness world={secondWorld} />);
  await waitFor(() => expect(screen.getByTestId("world-plan-publication").getAttribute("data-work-object")).toContain(`local-plan:${secondWorld}:`));
  expect(screen.getByTestId("world-plan-publication")).not.toHaveAttribute("data-instance-key", firstIdentity);
  const worldBKey = `dmb:world-plan-local-draft:v2:${secondWorld}`;
  const worldBJournal = readSelectedPlanDraft(worldBKey);
  worldAControls.changeTitle({ target: { value: "Cross World title" } });
  worldAControls.bold();
  worldAControls.save();
  expect(readSelectedPlanDraft(worldAKey)).toBe(worldAJournal);
  expect(readSelectedPlanDraft(worldBKey)).toBe(worldBJournal);
  rerender(<Harness world={secondWorld} show={false} />);
  await waitFor(() => expect(screen.getByTestId("world-plan-publication")).toHaveAttribute("data-work-object", "none"));
});

it("keeps the checked-in Session 29 linked Plan safely editable after root-quote support", async () => {
  const record = mockSavedPlanForAgent();
  const session29Plan = readFileSync(
    "../../corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/Session Prep/Session 29 - Buddy Plan.md",
    "utf8",
  );
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record,
    markdown: session29Plan,
    content_sha256: "d".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: 7,
  });
  const location = `/plan?world=${worldId}&documentId=${savedAgentPlanId}`;
  window.history.replaceState({}, "", location);
  render(
    <SelectedWorldProvider locationSnapshot={location}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );

  const editorSurface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  expect(screen.queryByRole("alert", { name: "Markdown preservation warning" })).not.toBeInTheDocument();
  expect(editorSurface.querySelector(".ProseMirror")).toHaveAttribute("contenteditable", "true");
  expect(editorSurface).toHaveTextContent("Session 29 is about giving the table ownership again.");
  expect(editorSurface).toHaveTextContent("For the first time in what feels like hours, nothing new is crawling out of the ground.");
  await waitFor(() => expect(editorSurface.querySelectorAll(".graph-node-reference-view")).toHaveLength(72));
  await waitFor(() => expect(editorSurface.querySelectorAll("[data-dmb-playable-id]")).toHaveLength(90));
  expect(JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`) ?? "null").markdown).toBe(session29Plan);
});

it("offers an opening Scene for an already prepared single-Beat Plan", async () => {
  const notes = '<!-- dmb-playable-element:v2 kind=beat id=beat:opening beat_kind=spine -->\n## Opening\n\nA ferryman asks for help.\n';
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, notes);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  const add = await screen.findByRole("button", {name:"Add opening card"});
  await waitFor(() => expect(add).toBeEnabled());
  fireEvent.click(add);
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("Opening scene");
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("A ferryman asks for help.");
  expect(screen.queryByRole("button", {name:"Add opening card"})).not.toBeInTheDocument();
});

it("offers preparation when a marker appears only inside a fenced example", async () => {
  const notes = 'A clue.\n\n```text\ndmb-playable-element: example\n```\n';
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, notes);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  const prepare = await screen.findByRole("button", {name:"Build from outline"});
  expect(prepare).toBeDisabled();
  expect(await screen.findByRole("alert", {name:"Markdown preservation warning"})).toBeInTheDocument();
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("dmb-playable-element: example");
});

it("prepares saved one-shot notes for Play, saves them, and opens the saved Plan", async () => {
  const notes = "The Lantern at Hollow Bridge\n\nHook: Find the stolen lantern.\n\nTwist: The lantern keeps the spirits asleep.\n";
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, notes);
  const prior = await liveApi.getWorldOwnedPlanCommittedRevision(savedAgentPlanId);
  const getCommitted = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue({...prior, has_divergent_working_copy:false});
  vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async request => ({
    schema_version:"dmb_tiptap_markdown_write_prepare_v2",scope_mode:"world",world_id:worldId,
    document_id:savedAgentPlanId,title:request.title!,target_relpath:record.target_relpath!,
    target_display_path:record.target_relpath!,registry_revision:8,file_exists:true,
    writer_ok:true,writer_confirm_token:"prepare-prose-plan",warnings:[],diagnostics:[],
  }));
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockImplementation(async request => {
    const savedMarkdown = request.markdown.replace(/\n+$/, "") + "\n";
    const digest = createHash("sha256").update(savedMarkdown).digest("hex");
    getCommitted.mockResolvedValue({...prior, object_revision:9, revision_n:5,
      work_revision_id:"dddddddd-dddd-4ddd-8ddd-dddddddddddd", markdown:savedMarkdown,
      content_sha256:digest, has_divergent_working_copy:false});
    return {schema_version:"dmb_tiptap_markdown_write_commit_v2",scope_mode:"world",world_id:worldId,
      document_id:savedAgentPlanId,title:request.title!,target_relpath:record.target_relpath!,
      target_display_path:record.target_relpath!,registry_revision:9,committed_revision:9,
      committed_record:{...record,revision:9},normalized_content_sha256:digest,
      writer_ok:true,writer_phase:"commit",diagnostics:[]};
  });
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  const prepare = await screen.findByRole("button", {name:"Build from outline"});
  await waitFor(() => expect(prepare).toBeEnabled());
  expect(screen.getByTestId("surface-context-host")).toContainElement(prepare);
  expect(screen.getByRole("button", {name:"Start Play"})).toBeDisabled();
  fireEvent.click(screen.getByRole("button", {name:"Edit Markdown source"}));
  expect(prepare).toBeDisabled();
  expect(prepare).toHaveAccessibleDescription("Return to the editor to prepare the whole Plan.");
  fireEvent.click(screen.getByRole("button", {name:"Return to editor"}));
  await waitFor(() => expect(prepare).toBeEnabled());
  fireEvent.click(prepare);
  fireEvent.click(screen.getByRole("button", { name: "Build cards from outline" }));
  expect(screen.getByRole("button", {name:"Start Play"})).toBeDisabled();
  await waitFor(() => expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("Opening"));
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("The lantern keeps the spirits asleep.");
  await act(async () => { capturedPlanControls().save(); });
  await waitFor(() => expect(commit).toHaveBeenCalledOnce());
  expect(commit.mock.calls[0][0].markdown).toContain("kind=beat");
  expect(commit.mock.calls[0][0].markdown).toContain("Hook: Find the stolen lantern.");
  const review = screen.getByRole("button", {name:"Start Play"});
  await waitFor(() => expect(review).toBeEnabled());
  fireEvent.click(review);
  await screen.findByRole("heading", {name:"Play this Plan"});
});

it("starts the exact saved Plan without a review screen or editor remount", async () => {
  const markdown = currentTwoScenePlanMarkdown.replace("### Warehouse", "### Warehouse\n\n[Read source](#dmb-ref:citation:passage_11111111-1111-4111-8111-111111111111_0)\n")
    .replace('<!-- dmb-playable-element:v2 kind=scene id=scene:warehouse -->', `
<!-- dmb-playable-element:v2 kind=choice id=choice:gate scene=scene:arrival -->
### Where to?

<!-- dmb-playable-element:v2 kind=option id=option:warehouse activates=scene:warehouse -->
- Follow the keeper

<!-- dmb-playable-element:v2 kind=scene id=scene:warehouse -->`);
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, markdown);
  const sessionApi = await import('../combat/runEncountersApi');
  const preview = vi.spyOn(sessionApi, 'previewSession').mockImplementation(async (_world, source, entry) => ({
    request: {...source, schema_version:'dmb_world_session_create_v1', entry_scene_id:entry ?? 'scene:arrival', encounters:[]},
    scenes:[{scene_id:'scene:arrival',name:'Arrival',template:null,encounter_name:null,enemies:[]},
      {scene_id:'scene:warehouse',name:'Warehouse',template:null,encounter_name:null,enemies:[]}],
    excluded_orphan_count:0,
  }));
  const committed = {
    schema_version: "dmb_workspace_committed_revision_v2" as const,
    scope_mode: "world" as const,
    world_id: worldId,
    campaign_id: null,
    document_id: record.document_id,
    kind: "plan" as const,
    title: "Of Conks Session Plan",
    status: "active" as const,
    object_revision: 7,
    work_revision_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    revision_n: 4,
    markdown,
    content_sha256: "b".repeat(64),
    has_divergent_working_copy: false,
    target_relpath: record.target_relpath,
  } satisfies WorldOwnedCommittedRevisionV2;
  const getCommitted = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision)
    .mockResolvedValue(committed);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  window.history.replaceState({}, "", location);
  render(
    <SelectedWorldProvider locationSnapshot={location}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );

  const start = await screen.findByTestId("world-plan-start-play");
  await waitFor(() => expect(start).toBeEnabled());
  expect(start).toHaveAccessibleName("Start Play");
  const page = screen.getByTestId("world-owned-plan");
  const bar = screen.getByTestId("surface-context-host");
  expect(bar).toContainElement(start);
  expect(screen.queryByRole("group", { name: "Plan view" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Recaps", exact: true })).not.toBeInTheDocument();
  expect(within(bar).queryByRole("button", { name: /^(Document|Markdown|Download Plan)$/ })).not.toBeInTheDocument();
  expect(within(page).queryByRole("group", { name: "Plan view" })).not.toBeInTheDocument();
  expect(within(page).queryByText("Plan changes stay local until you choose Save Adventure.")).not.toBeInTheDocument();
  await screen.findByRole('region',{name:'Focused card'});
  const mountedEditor=screen.getByTestId('world-owned-plan-markdown-editor');
  expect(screen.getByRole('button',{name:'Show card: Arrival'})).toHaveAttribute('aria-current','true');
  fireEvent.click(within(bar).getByRole('button',{name:'Next card'}));
  expect(screen.getByRole('button',{name:'Show card: Warehouse'})).toHaveAttribute('aria-current','true');
  const beforeText=mountedEditor.textContent;
  let finishVerification!: (value: WorldOwnedCommittedRevisionV2) => void;
  getCommitted.mockClear();
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockClear();
  getCommitted.mockImplementationOnce(() => new Promise(resolve => { finishVerification = resolve; }));
  fireEvent.click(start);
  expect(start).toBeDisabled();
  expect(start).toHaveAccessibleName("Verifying saved Plan…");
  await waitFor(() => expect(finishVerification).toBeDefined());
  await act(async () => { finishVerification(committed); });

  await screen.findByRole('heading',{name:'Play this Plan'});
  expect(window.location.pathname).toBe('/plan');
  expect(new URLSearchParams(window.location.search).get('documentId')).toBe(record.document_id);
  expect(screen.getByTestId('world-owned-plan-markdown-editor')).toBe(mountedEditor);
  expect(mountedEditor.textContent).toBe(beforeText);
  expect(screen.getByRole('button',{name:'Show card: Warehouse'})).toHaveAttribute('aria-current','true');
  expect(getCommitted).toHaveBeenCalledWith(record.document_id);
  await waitFor(() => expect(preview).toHaveBeenCalledOnce());
  expect(getCommitted.mock.invocationCallOrder.filter(order => order < preview.mock.invocationCallOrder[0])).toHaveLength(1);
  expect(liveApi.getWorldOwnedPlanSnapshot).not.toHaveBeenCalled();
  expect(screen.queryByRole("button", { name: "Start session from Plan" })).not.toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Session preparation" })).not.toBeInTheDocument();
});

it.each(["lf", "crlf", "changed-body", "changed-space", "changed-hash", "changed-world", "changed-revision", "working-copy", "edit-during-check"] as const)(
  "starts Play after canonical authoring save without reopening, preserving guards: %s", async (mode) => {
    const initial = mode === "crlf" ? currentTwoScenePlanMarkdown.replace(/\n/g, "\r\n") : currentTwoScenePlanMarkdown + "\n\n";
    const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, initial);
    const prior = await liveApi.getWorldOwnedPlanCommittedRevision(savedAgentPlanId);
    const getCommitted = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue({
      ...prior, work_revision_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc", has_divergent_working_copy: false,
    });
    vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async request => ({
      schema_version: "dmb_tiptap_markdown_write_prepare_v2", scope_mode: "world", world_id: worldId,
      document_id: savedAgentPlanId, title: request.title!, target_relpath: record.target_relpath!,
      target_display_path: record.target_relpath!, registry_revision: 8, file_exists: true,
      writer_ok: true, writer_confirm_token: "canonical-save", warnings: [], diagnostics: [],
    }));
    let saved!: WorldOwnedCommittedRevisionV2;
    const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockImplementation(async request => {
      // Actual writer normalization, rather than an echo of submitted bytes.
      const markdown = (request.markdown.replace(/\n+$/, "") + "\n").replace(/\r\n?/g, "\n");
      const digest = createHash("sha256").update(markdown).digest("hex");
      saved = { ...prior, object_revision: 9, revision_n: 5, title: request.title!,
        work_revision_id: "dddddddd-dddd-4ddd-8ddd-dddddddddddd", markdown, content_sha256: digest,
        has_divergent_working_copy: false };
      getCommitted.mockResolvedValue(saved);
      return { schema_version: "dmb_tiptap_markdown_write_commit_v2", scope_mode: "world", world_id: worldId,
        document_id: savedAgentPlanId, title: request.title!, target_relpath: record.target_relpath!,
        target_display_path: record.target_relpath!, registry_revision: 9, committed_revision: 9,
        committed_record: { ...record, title: request.title!, revision: 9 },
        normalized_content_sha256: digest, writer_ok: true, writer_phase: "commit", diagnostics: [] };
    });
    const location = `/plan?world=${worldId}&documentId=${savedAgentPlanId}`;
    window.history.replaceState({}, "", location);
    render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
    await screen.findByTestId("world-owned-plan-markdown-editor");
    await waitFor(() => expect(screen.getByTestId("world-plan-start-play")).toBeEnabled());
    const mounted = screen.getByTestId("world-owned-plan-markdown-editor");
    act(() => capturedPlanControls().changeTitle({ target: { value: "Renamed canonical Plan" } }));
    await act(async () => { capturedPlanControls().save(); });
    await waitFor(() => expect(commit).toHaveBeenCalledOnce());
    const submitted = commit.mock.calls[0][0].markdown;
    if (mode === "crlf") expect(submitted).toContain("\r\n");
    else expect(submitted).toMatch(/\n{3}$/);
    expect(saved.markdown).not.toBe(submitted);
    const start = screen.getByTestId("world-plan-start-play");
    await waitFor(() => expect(start).toBeEnabled());
    if (mode === "changed-body") getCommitted.mockResolvedValue({ ...saved, markdown: saved.markdown.replace("keeper", "stranger") });
    if (mode === "changed-hash") getCommitted.mockResolvedValue({ ...saved, content_sha256: "f".repeat(64) });
    if (mode === "changed-space") getCommitted.mockResolvedValue({ ...saved, markdown: saved.markdown.replace("keeper", "keeper ") });
    if (mode === "changed-world") getCommitted.mockResolvedValue({ ...saved, world_id: "foreign-world" });
    if (mode === "changed-revision") getCommitted.mockResolvedValue({ ...saved, object_revision: saved.object_revision + 1 });
    if (mode === "working-copy") getCommitted.mockResolvedValue({ ...saved, has_divergent_working_copy: true });
    let release!: (value: WorldOwnedCommittedRevisionV2) => void;
    if (mode === "edit-during-check") getCommitted.mockImplementationOnce(() => new Promise(resolve => { release = resolve; }));
    fireEvent.click(start);
    if (mode === "edit-during-check") {
      await waitFor(() => expect(release).toBeDefined());
      act(() => capturedPlanControls().changeTitle({ target: { value: "New unsaved title" } }));
      await act(async () => { release(saved); });
    }
    if (mode === "lf" || mode === "crlf") {
      await screen.findByRole("heading", { name: "Play this Plan" });
      expect(planEncounterCapture.context?.verifiedPlan).toEqual({revisionN:saved.revision_n,workRevisionId:saved.work_revision_id,contentSha256:saved.content_sha256});
      expect(screen.queryByTestId("world-plan-start-play-error")).not.toBeInTheDocument();
      expect(screen.getByTestId("world-owned-plan-markdown-editor")).toBe(mounted);
      expect(JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)!).markdown).toBe(submitted);
      expect(window.location.pathname).toBe("/plan");
    } else {
      await screen.findByTestId("world-plan-start-play-error");
      expect(planEncounterCapture.context?.verifiedPlan).toBeNull();
      expect(screen.queryByRole("heading", { name: "Play this Plan" })).not.toBeInTheDocument();
    }
  },
);

it("keeps Start Play disabled while the selected World Plan has unsaved edits", async () => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const committed = {
    schema_version: "dmb_workspace_committed_revision_v2" as const,
    scope_mode: "world" as const,
    world_id: worldId,
    campaign_id: null,
    document_id: record.document_id,
    kind: "plan" as const,
    title: "Of Conks Session Plan",
    status: "active" as const,
    object_revision: 7,
    work_revision_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    revision_n: 4,
    markdown: currentTwoScenePlanMarkdown,
    content_sha256: "b".repeat(64),
    has_divergent_working_copy: false,
    target_relpath: record.target_relpath,
  } satisfies WorldOwnedCommittedRevisionV2;
  vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue(committed);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  window.history.replaceState({}, "", location);
  render(
    <SelectedWorldProvider locationSnapshot={location}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );

  const start = await screen.findByTestId("world-plan-start-play");
  await waitFor(() => expect(start).toBeEnabled());
  act(() => capturedPlanControls().changeTitle({ target: { value: "Unsaved title" } }));

  expect(start).toBeDisabled();
  expect(start).toHaveAccessibleName("Start Play");
  expect(screen.getByTestId("world-plan-start-play-disabled")).toHaveTextContent(/clean, committed Plan/i);
  expect(screen.queryByRole("button", { name: "Download Plan" })).not.toBeInTheDocument();
});

it("keeps an extra newline in a blocked Markdown repair draft on reload", async () => {
  const source = twoScenePlanMarkdown + "\n<widget>Unrepresentable widget.</widget>\n";
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, source);
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  localStorage.setItem(key, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: record.document_id, title: record.title, markdown: source + "\n", revision: 7,
  }));
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  fireEvent.click(await screen.findByRole("button", { name: "Repair Markdown", exact: true }));
  expect(await screen.findByRole("textbox", { name: "Plan Markdown" })).toHaveValue(source + "\n");
  expect(JSON.parse(readSelectedPlanDraft(key)!).markdown).toBe(source + "\n");
});

it("preserves unsupported source and recovery bytes and refuses Save before prepare or commit", async () => {
  const record = mockSavedPlanForAgent();
  const unsupportedMarkdown = "# Plan\n\n<widget>Unrepresentable widget.</widget>\n";
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record,
    markdown: unsupportedMarkdown,
    content_sha256: "e".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: 7,
  });
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("prepare must not be called"));
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockRejectedValue(new Error("commit must not be called"));
  const location = `/plan?world=${worldId}&documentId=${savedAgentPlanId}`;
  window.history.replaceState({}, "", location);
  render(
    <SelectedWorldProvider locationSnapshot={location}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );

  const editorSurface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByRole("button", { name: "Save Adventure" })).toBeDisabled());
  expect(screen.getByRole("alert", { name: "Markdown preservation warning" })).toHaveTextContent(/cannot safely preserve/i);
  expect(screen.getByRole("alert", { name: "Markdown preservation warning" })).toHaveTextContent("Use Repair Markdown");
  expect(editorSurface.querySelector(".ProseMirror")).toHaveAttribute("contenteditable", "false");
  const recoveryKey = `dmb:world-plan-local-draft:v2:${worldId}`;
  const recoveryBytes = readSelectedPlanDraft(recoveryKey);
  expect(JSON.parse(recoveryBytes ?? "null").markdown).toBe(unsupportedMarkdown);

  fireEvent.click(screen.getByRole("button", { name: "Repair Markdown", exact: true }));
  expect(await screen.findByRole("textbox", { name: "Plan Markdown" })).toHaveValue(unsupportedMarkdown);
  fireEvent.click(screen.getByRole("button", { name: "Finish Markdown repair" }));
  expect(screen.queryByRole("textbox", { name: "Plan Markdown" })).not.toBeInTheDocument();

  await act(async () => { capturedPlanControls().save(); });

  expect(prepare).not.toHaveBeenCalled();
  expect(commit).not.toHaveBeenCalled();
  expect(readSelectedPlanDraft(recoveryKey)).toBe(recoveryBytes);
});

it("continues writing after Shift Enter in a heading without resetting the editor", async () => {
  mockSavedPlanForAgent();
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("prepare must not be called"));
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockRejectedValue(new Error("commit must not be called"));
  const location = `/plan?world=${worldId}&documentId=${savedAgentPlanId}`;
  window.history.replaceState({}, "", location);
  render(
    <SelectedWorldProvider locationSnapshot={location}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );

  const editorSurface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(editorSurface.querySelector(".ProseMirror")).toHaveTextContent("The keeper waits beneath the black arch."));
  const proseMirror = editorSurface.querySelector(".ProseMirror") as HTMLElement;
  const textWalker = document.createTreeWalker(proseMirror, NodeFilter.SHOW_TEXT);
  let textNode: Text | null = null;
  if (textWalker.nextNode()) textNode = textWalker.currentNode as Text;
  if (!textNode) throw new Error("Expected Plan editor text before testing a hard break.");
  const range = document.createRange();
  range.setStart(textNode, textNode.textContent?.length ?? 0);
  range.collapse(true);
  const selection = window.getSelection();
  selection?.removeAllRanges();
  selection?.addRange(range);
  fireEvent.mouseUp(proseMirror);

  const editor = (proseMirror as HTMLElement & {editor: Editor}).editor;
  editor.view.setProps({handleScrollToSelection: () => true});
  act(() => { editor.commands.setTextSelection(editor.state.doc.firstChild!.nodeSize - 1); });
  fireEvent.keyDown(proseMirror, { key: "Enter", code: "Enter", shiftKey: true });
  expect(editor.state.selection.$from.parent.type.name).toBe("paragraph");
  act(() => { editor.commands.insertContent("New paragraph."); });
  expect(editorSurface.querySelector(".ProseMirror")).toBe(proseMirror);
  expect(proseMirror).toHaveTextContent("New paragraph.");
  expect(proseMirror).toHaveTextContent("The keeper waits beneath the black arch.");
  expect(screen.queryByRole("alert")).toBeNull();
  expect(prepare).not.toHaveBeenCalled();
  expect(commit).not.toHaveBeenCalled();
});


it.each(["append","promote","decision"])("authors playable structure through Plan toolbar and explicit Save, retaining identities after reopen (%s)", async mode => {
  vi.spyOn(window,"scrollBy").mockImplementation(()=>{});
  const rect=DOMRect.fromRect({x:0,y:0,width:1,height:1});
  const oldRects=Object.getOwnPropertyDescriptor(Range.prototype,"getClientRects");
  const oldRect=Object.getOwnPropertyDescriptor(Range.prototype,"getBoundingClientRect");
  Object.defineProperty(Range.prototype,"getClientRects",{configurable:true,value:()=>[rect]});
  Object.defineProperty(Range.prototype,"getBoundingClientRect",{configurable:true,value:()=>rect});
  try {
    const envelope="---\r\ntitle: Preserved Plan metadata\r\n---\r\n";
    const record=mockSavedPlanForAgent(savedAgentPlanId,7,7,envelope+"# Authored session\n\nSource quotation retained.\n"+(mode==="promote"?"\n## Preparation\n\n### Arrival\n\n| Lead | Choice |\n| --- | --- |\n| Tavern | Optional |\n":""));
    const prepare=vi.spyOn(liveApi,"prepareTiptapMarkdownWrite").mockResolvedValue({schema_version:"dmb_tiptap_markdown_write_prepare_v2",scope_mode:"world",world_id:worldId,document_id:savedAgentPlanId,title:"Renamed typed Plan",target_relpath:record.target_relpath!,target_display_path:record.target_relpath!,registry_revision:8,file_exists:true,writer_ok:true,writer_confirm_token:"structure-save",warnings:[],diagnostics:[]});
    let saved="";
    const commit=vi.spyOn(liveApi,"commitWorldOwnedPlanMarkdownWrite").mockImplementation(async request=>{
      saved=request.markdown;const digest=createHash("sha256").update(saved).digest("hex");const nextRecord={...record,title:request.title!,revision:9};
      const prior=await liveApi.getWorldOwnedPlanCommittedRevision(savedAgentPlanId);
      vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue({...prior,object_revision:9,revision_n:5,work_revision_id:"structure-work-revision",markdown:saved,content_sha256:digest,has_divergent_working_copy:false});
      vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({schema_version:"dmb_workspace_document_snapshot_v2",record:nextRecord,markdown:saved,content_sha256:digest,file_fingerprint:"postgres",file_exists:true,loaded_revision:9});
      return {schema_version:"dmb_tiptap_markdown_write_commit_v2",scope_mode:"world",world_id:worldId,document_id:savedAgentPlanId,title:request.title!,target_relpath:record.target_relpath!,target_display_path:record.target_relpath!,registry_revision:9,committed_revision:9,committed_record:nextRecord,normalized_content_sha256:digest,writer_ok:true,writer_phase:"commit",diagnostics:[]};
    });
    const pageTree=<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>;
    window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${savedAgentPlanId}`);
    const mounted=render(pageTree);
    await screen.findByTestId("world-owned-plan");
    const beat=await screen.findByRole("button",{name:"Add Beat",exact:true});
    await waitFor(()=>expect(beat).toBeEnabled());
    fireEvent.change(screen.getByRole("textbox",{name:"Adventure title",exact:true}),{target:{value:"Renamed typed Plan"}});
    expect(screen.getByRole("button",{name:"Add Scene to this Beat"})).toBeDisabled();
    const oldAction=(chromeCapture.editorTools as {tools:{sections:Array<{actions:Array<{label:string;onClick:()=>void}>}>}}).tools.sections.flatMap(section=>section.actions).find(action=>action.label === "Add Beat")!.onClick;
    if(mode!=='promote') {
      fireEvent.click(beat);
      await screen.findByRole("heading",{name:"New Beat",exact:true});
      const scene=screen.getByRole("button",{name:"Add Scene to this Beat"});await waitFor(()=>expect(scene).toBeEnabled());fireEvent.click(scene);
      await screen.findByRole("heading",{name:"New Scene",exact:true});
      if(mode==='decision'){
        const addChoice=await screen.findByRole('button',{name:'Add Choice',exact:true});
        await waitFor(()=>expect(addChoice).toBeEnabled());fireEvent.click(addChoice);
        await screen.findByRole('heading',{name:'New Choice',exact:true});
        const addOption=screen.getByRole('button',{name:'Add Option',exact:true});
        await waitFor(()=>expect(addOption).toBeEnabled());fireEvent.click(addOption);
        await screen.findByText('New option',{exact:true});
      }
    } else {
      const liveEditor=(screen.getByTestId('world-owned-plan-markdown-editor').querySelector('.ProseMirror') as any).editor;
      const select=(text:string)=>act(()=>{liveEditor.state.doc.forEach((node:any,pos:number)=>{if(node.type.name==='heading'&&node.textContent===text)liveEditor.commands.setTextSelection(pos+1);});});
      select('Preparation');fireEvent.click(await screen.findByRole('button',{name:'Make this a Beat',exact:true}));
      select('Arrival');fireEvent.click(await screen.findByRole('button',{name:'Make this a Scene',exact:true}));
      expect(screen.queryByRole('heading',{name:'New Beat',exact:true})).not.toBeInTheDocument();
      expect(screen.getByRole('table')).toHaveTextContent('Optional');
    }
    act(()=>oldAction());
    const beatNodes = screen.getByTestId("world-owned-plan-markdown-editor").querySelectorAll('[data-dmb-playable-kind="beat"]');
    expect(Array.from(beatNodes, node => node.textContent)).toEqual([mode !== "promote" ? "New Beat" : "Preparation"]);
    expect(prepare).not.toHaveBeenCalled();expect(commit).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button",{name:"Save Adventure",exact:true}));
    await waitFor(()=>expect(commit).toHaveBeenCalledOnce());
    await screen.findByText("Saved to this World.");
    expect(saved.startsWith(envelope)).toBe(true);
    if(mode==='promote')expect(saved).toContain('| Tavern | Optional |');
    if(mode==='decision'){
      expect(saved.match(/kind=choice id=/g)).toHaveLength(1);
      expect(saved.match(/kind=option id=/g)).toHaveLength(3);
      expect(saved).toContain('First option');expect(saved).toContain('New option');
    }
    const identities=saved.match(/id=(?:beat|scene):[^ ]+/g);expect(identities).toHaveLength(2);expect(saved).toContain("Source quotation retained.");
    mounted.unmount();render(pageTree);await screen.findByRole("heading",{name:mode!=='promote'?"New Scene":"Arrival",exact:true});
    const editor=screen.getByTestId("world-owned-plan-markdown-editor");
    expect(editor).toHaveTextContent("Source quotation retained.");
    expect(editor.querySelector('[data-dmb-playable-id]')?.getAttribute('data-dmb-playable-id')).toBe(identities![0].slice(3));
  } finally {
    if(oldRects)Object.defineProperty(Range.prototype,"getClientRects",oldRects);else Reflect.deleteProperty(Range.prototype,"getClientRects");
    if(oldRect)Object.defineProperty(Range.prototype,"getBoundingClientRect",oldRect);else Reflect.deleteProperty(Range.prototype,"getBoundingClientRect");
  }
});


it.each(["ordinary", "lost", "newer", "during prepare", "conflict", "conflict after reload", "legacy"] as const)("persists Adventure title intent through %s save recovery", async (mode) => {
  const hasNewerEdit = mode === "newer" || mode === "during prepare";
  const conflict = mode === "conflict" || mode === "conflict after reload";
  const record = mockSavedPlanForAgent();
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  let serverRecord = record;
  const digest = createHash("sha256").update(savedAgentPlanText).digest("hex");
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockImplementation(async () => ({
    schema_version: "dmb_workspace_document_snapshot_v2", record: serverRecord,
    markdown: savedAgentPlanText, content_sha256: digest, file_fingerprint: "postgres",
    file_exists: true, loaded_revision: serverRecord.revision,
  }));
  const prior = await liveApi.getWorldOwnedPlanCommittedRevision(savedAgentPlanId);
  vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockImplementation(async () => ({
    ...prior, title: serverRecord.title, object_revision: serverRecord.revision,
    markdown: savedAgentPlanText, content_sha256: digest, has_divergent_working_copy: false,
  }));
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async request => ({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2", scope_mode: "world", world_id: worldId,
    document_id: savedAgentPlanId, title: request.title!, target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!, registry_revision: request.expected_revision + 1,
    file_exists: true, writer_ok: true, writer_confirm_token: "rename-token", warnings: [], diagnostics: [],
  }));
  let resolveCommit!: () => void;
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockImplementation(async request => {
    if (hasNewerEdit) await new Promise<void>(resolve => { resolveCommit = resolve; });
    serverRecord = { ...record, title: conflict ? "Another writer title" : request.title!, revision: 9, updated_at: "2026-10-18T16:45:00Z" };
    if (mode === "lost" || conflict) throw new Error("rename response lost");
    return { schema_version: "dmb_tiptap_markdown_write_commit_v2", scope_mode: "world", world_id: worldId,
      document_id: savedAgentPlanId, title: serverRecord.title, target_relpath: record.target_relpath!,
      target_display_path: record.target_relpath!, registry_revision: 9, committed_revision: 9,
      committed_record: serverRecord, normalized_content_sha256: digest, writer_ok: true,
      writer_phase: "commit", diagnostics: [] };
  });
  const tree = <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><VerifiedPlanPage /></SelectedWorldProvider>;
  if (mode === "legacy") {
    localStorage.setItem(key, JSON.stringify({ schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world",
      world_id: worldId, document_id: savedAgentPlanId, title: record.title, markdown: savedAgentPlanText,
      revision: 7, edit_generation: 1, pending_write: { phase: "commit", base_revision: 6,
        prepared_revision: 7, base_markdown: "# Prior\n", markdown: savedAgentPlanText, edit_generation: 1 } }));
  }
  let mounted = render(tree);
  await screen.findByTestId("world-owned-plan");
  await waitFor(() => expect(screen.getByRole("button", { name: mode === "legacy" ? "Retry save" : "Save Adventure" })).toBeEnabled());
  if (mode !== "legacy") {
    const reads = vi.spyOn(Storage.prototype, "getItem");
    fireEvent.change(screen.getByLabelText("Adventure title"), { target: { value: "  Renamed Plan  " } });
    const draftReads = reads.mock.calls.filter(([name]) => name === planDocumentDraftKey(key, savedAgentPlanId));
    reads.mockRestore();
    expect(draftReads).toHaveLength(1);
  }
  const saveReads = mode === "ordinary" ? vi.spyOn(Storage.prototype, "getItem") : null;
  fireEvent.click(screen.getByRole("button", { name: mode === "legacy" ? "Retry save" : "Save Adventure" }));
  if (mode === "legacy") {
    await screen.findByText("Saved to this World.");
    expect(prepare).not.toHaveBeenCalled(); expect(commit).not.toHaveBeenCalled();
    expect(JSON.parse(readSelectedPlanDraft(key)!)).toMatchObject({ title: record.title, pending_write: null });
    return;
  }
  if (mode === "during prepare") {
    expect(prepare).toHaveBeenCalledOnce();
    expect(commit).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Adventure title"), { target: { value: "Newer local title" } });
  }
  await waitFor(() => expect(commit).toHaveBeenCalledOnce());
  if (saveReads) {
    const slot = planDocumentDraftKey(key, savedAgentPlanId);
    const beforePrepare = saveReads.mock.calls.filter(([name], index) =>
      name === slot && saveReads.mock.invocationCallOrder[index] < prepare.mock.invocationCallOrder[0]);
    saveReads.mockRestore();
    expect(beforePrepare).toHaveLength(1);
  }
  expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ title: "Renamed Plan", markdown: savedAgentPlanText }));
  expect(commit).toHaveBeenCalledWith(expect.objectContaining({ title: "Renamed Plan", markdown: savedAgentPlanText }));
  if (hasNewerEdit) {
    expect(JSON.parse(readSelectedPlanDraft(key)!)).toMatchObject({ pending_write: { title: "Renamed Plan", base_title: record.title } });
    if (mode === "newer") fireEvent.change(screen.getByLabelText("Adventure title"), { target: { value: "Newer local title" } });
    expect(JSON.parse(readSelectedPlanDraft(key)!)).toMatchObject({
      title: "Newer local title", revision: 8, pending_write: {phase: "commit", prepared_revision: 8},
    });
    await act(async () => resolveCommit());
  }
  if (mode === "lost" || conflict) {
    await screen.findByText("rename response lost");
    if (mode !== "conflict") {
      mounted.unmount(); mounted = render(tree);
      await screen.findByTestId("world-owned-plan");
    }
    await waitFor(() => expect(screen.getByRole("button", { name: "Retry save" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Retry save" }));
    if (conflict) {
      await screen.findByText(/previous save outcome cannot be proven/);
      expect(JSON.parse(readSelectedPlanDraft(key)!)).toMatchObject({ pending_write: { title: "Renamed Plan" } });
      fireEvent.click(screen.getByRole("button", { name: "Use saved Plan version" }));
      expect(screen.getByLabelText("Adventure title")).toHaveValue(serverRecord.title);
      expect(document.querySelector(".durable-save-status time")).toHaveAttribute("dateTime", "2026-10-18T16:45:00.000Z");
      fireEvent.click(screen.getByLabelText("Load Adventure"));
      expect(await screen.findByRole("button", { name: serverRecord.title })).toHaveAttribute("aria-current", "page");
      expect(JSON.parse(readSelectedPlanDraft(key)!)).toMatchObject({ revision: 9, title: serverRecord.title, pending_write: null });
      expect(commit).toHaveBeenCalledOnce();
      return;
    }
  }
  await screen.findByText("Saved to this World.");
  expect(JSON.parse(readSelectedPlanDraft(key)!)).toMatchObject({ title: hasNewerEdit ? "Newer local title" : "Renamed Plan", pending_write: null });
  mounted.unmount(); render(tree);
  await screen.findByTestId("world-owned-plan");
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue(hasNewerEdit ? "Newer local title" : "Renamed Plan"));
  expect(commit).toHaveBeenCalledOnce();
});

function mockPlanAutosave(record: ReturnType<typeof mockSavedPlanForAgent>) {
  const committedAt = "2026-10-18T16:30:00Z";
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async (request) => ({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: request.title!,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: request.expected_revision! + 1,
    file_exists: true,
    writer_ok: true,
    writer_confirm_token: "autosave-token",
    warnings: [],
    diagnostics: [],
  }));
  const receipt = (title: string, revision: number): Awaited<ReturnType<typeof liveApi.savePlanEditor>> => ({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: revision,
    committed_revision: revision,
    committed_record: { ...record, title, revision, updated_at: committedAt },
    normalized_content_sha256: "c".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  });
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockImplementation(
    async (request) => receipt(request.title!, request.expected_revision!),
  );
  const singleSave = vi.spyOn(liveApi, "savePlanEditor").mockImplementation(
    async (request) => receipt(request.title, request.expected_revision + 2),
  );
  return {prepare, commit, singleSave};
}

it("keeps the same scene's cues through autosave and uses the new saved revision for suggestions", async () => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const {singleSave} = mockPlanAutosave(record);
  const save = singleSave.getMockImplementation()!;
  let finishSave!: () => void;
  const saveWait = new Promise<void>(resolve => { finishSave = resolve; });
  singleSave.mockImplementationOnce(async request => {
    await saveWait;
    return save(request);
  });
  vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
    status: "local_operator", subject: null, displayName: null,
  });
  const pins = vi.spyOn(looseEndsApi, "listScenePins").mockImplementation(async target =>
    target.sceneId === "scene:arrival" ? [{ thread_id: "thread", title: "Borrowed key", cue: "Ask the keeper." }] : [],
  );
  const cues = vi.spyOn(opportunitiesApi, "listIdeaCues").mockImplementation(async target =>
    target.sceneId === "scene:arrival" ? [{ cue_id: "idea", title: "A warm lantern", cue: "Light spills under the door." }] : [],
  );
  let finishOldSuggestion!: (result: opportunitiesApi.Suggestions) => void;
  const suggest = vi.spyOn(opportunitiesApi, "suggestOpportunities")
    .mockImplementationOnce(() => new Promise(resolve => { finishOldSuggestion = resolve; }))
    .mockResolvedValue({ scene_title: "Current scene", reviewed_recaps: 0, suggestions: [] });
  render(<SelectedWorldProvider locationSnapshot={window.location.pathname + window.location.search}>
    <VerifiedPlanPage />
  </SelectedWorldProvider>);

  const panel = await screen.findByRole("complementary", {name: "Private loose end cues"});
  await within(panel).findByText("A warm lantern");
  expect(within(panel).getByText("Borrowed key")).toBeInTheDocument();
  const find = within(panel).getByRole("button", {name: "Find opportunities"});
  fireEvent.click(find);
  const oldSignal = suggest.mock.calls[0][3];
  expect(suggest.mock.calls[0][2]).toMatchObject({ sceneId: "scene:arrival", sourceRevision: 7 });

  const card = screen.getByRole("region", {name: "Focused card"});
  const editor = (card.querySelector(".ProseMirror") as HTMLElement & {editor: Editor}).editor;
  vi.useFakeTimers({toFake: ["setTimeout", "clearTimeout"]});
  await act(async () => { editor.commands.insertContent("Watch the gate. "); });
  await act(async () => { await vi.advanceTimersByTimeAsync(350); });
  expect(singleSave).toHaveBeenCalledOnce();
  expect(screen.getByRole("complementary", {name: "Private loose end cues"})).toBe(panel);
  expect(within(panel).getByText("A warm lantern")).toBeInTheDocument();
  expect(find).toBeDisabled();
  expect(within(panel).getByRole("button", {name: "Unpin Borrowed key"})).toBeDisabled();
  expect(oldSignal.aborted).toBe(true);

  await act(async () => { finishSave(); });
  expect(screen.getByRole("complementary", {name: "Private loose end cues"})).toBe(panel);
  expect(find).toBeEnabled();
  expect(pins).toHaveBeenCalledOnce();
  expect(cues).toHaveBeenCalledOnce();
  await act(async () => {
    finishOldSuggestion({ scene_title: "Retired scene", reviewed_recaps: 0, suggestions: [] });
    fireEvent.click(find);
  });
  expect(suggest.mock.calls[1][2]).toMatchObject({ sceneId: "scene:arrival", sourceRevision: 9 });
  expect(within(panel).getByText(/Saved scene · Current scene/)).toBeInTheDocument();
  expect(within(panel).queryByText(/Retired scene/)).not.toBeInTheDocument();

  await act(async () => { fireEvent.click(screen.getByRole("button", {name: "Next card"})); });
  const nextPanel = screen.getByRole("complementary", {name: "Private loose end cues"});
  expect(nextPanel).not.toBe(panel);
  expect(within(nextPanel).queryByText("A warm lantern")).not.toBeInTheDocument();
  expect(pins.mock.calls[1][0]).toMatchObject({ sceneId: "scene:warehouse" });
  expect(cues.mock.calls[1][0]).toMatchObject({ sceneId: "scene:warehouse" });
});

it("keeps the focused Adventure discussion reader across an unchanged autosave and retires it on navigation", async () => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const {singleSave} = mockPlanAutosave(record);
  let current:ReturnType<typeof useDiscussionOrigin> | undefined;
  function Reader() {
    const binding = useDiscussionOrigin("plan", "local", worldId);
    useLayoutEffect(() => { current = binding; });
    return null;
  }
  render(<SelectedWorldProvider locationSnapshot={window.location.pathname + window.location.search}>
    <WorldAgentConversationProvider worldId={worldId}>
      <VerifiedPlanPage /><Reader />
    </WorldAgentConversationProvider>
  </SelectedWorldProvider>);
  const card = await screen.findByRole("region", {name:"Focused card"});
  const editor = (card.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
  await waitFor(() => expect(planImageHostCapture.props.revision).toBe(7));
  vi.useFakeTimers({toFake:["setTimeout","clearTimeout"]});
  await act(async () => { editor.commands.insertContent("Opal Finch. "); });
  expect(planImageHostCapture.props.savedDirty).toBe(true);
  expect(planImageHostCapture.props.readWorkingTarget()).toBeNull();
  const pending = current!.draftReader!;
  const selection = editor.state.selection;
  await act(async () => { await vi.advanceTimersByTimeAsync(800); });
  expect(singleSave).toHaveBeenCalledOnce();
  expect(planImageHostCapture.props.revision).toBe(9);
  expect(planImageHostCapture.props.savedDirty).toBe(false);
  expect(editor.state.selection.eq(selection)).toBe(true);
  expect(pending.read()).toEqual({title:"Arrival", text:"Opal Finch. The keeper waits beneath the black arch.", selection:"", truncated:false});
  fireEvent.click(screen.getByRole("button", {name:"Next card"}));
  expect(pending.read()).toBeNull();
  fireEvent.click(screen.getByRole("button", {name:"Previous card"}));
  expect(pending.read()).toBeNull();
});

it.each([
  {surface: "focused card", source: twoScenePlanMarkdown, delay: 350},
  {surface: "full document", source: savedAgentPlanText, delay: 700},
])("autosaves an isolated $surface edit after $delay ms and shows the committed timestamp", async ({surface, source, delay}) => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, source);
  const {prepare, commit, singleSave} = mockPlanAutosave(record);
  const postGraph = vi.spyOn(liveApi, "postWorldGraphProjection");
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const editorSurface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByText("Saved", { exact: true })).toBeInTheDocument());

  vi.useFakeTimers();
  const element = editorSurface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor};
  await act(async () => { element.editor.commands.insertContent("The Plan is safely autosaved."); });
  await act(async () => { await vi.advanceTimersByTimeAsync(delay - 1); });
  expect(singleSave).not.toHaveBeenCalled();
  expect(prepare).not.toHaveBeenCalled();

  await act(async () => { await vi.advanceTimersByTimeAsync(1); });
  const expectedWrite = expect.objectContaining({
    world_id: worldId,
    document_id: record.document_id,
    expected_revision: 7,
    markdown: expect.stringContaining("The Plan is safely autosaved."),
  });
  if (surface === "focused card") {
    expect(singleSave).toHaveBeenCalledExactlyOnceWith(expectedWrite);
    expect(prepare).not.toHaveBeenCalled();
    expect(commit).not.toHaveBeenCalled();
  } else {
    expect(singleSave).not.toHaveBeenCalled();
    expect(prepare).toHaveBeenCalledExactlyOnceWith(expectedWrite);
    expect(commit).toHaveBeenCalledOnce();
  }
  expect(screen.getByText("Saved", { exact: true })).toBeInTheDocument();
  expect(document.querySelector(".durable-save-status time")).toHaveAttribute(
    "dateTime",
    "2026-10-18T16:30:00.000Z",
  );
  expect(postGraph).not.toHaveBeenCalled();
  expect(postTurn).not.toHaveBeenCalled();
});

it("defers an isolated Plan autosave during text composition", async () => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const {prepare, commit, singleSave} = mockPlanAutosave(record);
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByText("Saved", {exact: true})).toBeInTheDocument());
  const element = surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor};
  vi.useFakeTimers();
  await act(async () => { element.editor.commands.insertContent("A native edit."); });
  const composing = vi.spyOn(element.editor.view, "composing", "get").mockReturnValue(true);
  await act(async () => { await vi.advanceTimersByTimeAsync(350); });
  expect(singleSave).not.toHaveBeenCalled();

  composing.mockReturnValue(false);
  await act(async () => { await vi.advanceTimersByTimeAsync(699); });
  expect(singleSave).not.toHaveBeenCalled();
  await act(async () => { await vi.advanceTimersByTimeAsync(1); });
  expect(singleSave).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    markdown: expect.stringContaining("A native edit."),
  }));
  expect(prepare).not.toHaveBeenCalled();
  expect(commit).not.toHaveBeenCalled();
});

it("keeps a typing burst together after the first saved Plan body edit", async () => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const {prepare, commit, singleSave} = mockPlanAutosave(record);
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByText("Saved", {exact: true})).toBeInTheDocument());
  const element = surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor};
  vi.useFakeTimers();
  await act(async () => { element.editor.commands.insertContent("Three"); });
  await act(async () => { await vi.advanceTimersByTimeAsync(200); });
  await act(async () => { element.editor.commands.insertContent(" card"); });
  await act(async () => { await vi.advanceTimersByTimeAsync(500); });
  expect(singleSave).not.toHaveBeenCalled();
  await act(async () => { element.editor.commands.insertContent(" edits."); });
  await act(async () => { await vi.advanceTimersByTimeAsync(699); });
  expect(singleSave).not.toHaveBeenCalled();
  await act(async () => { await vi.advanceTimersByTimeAsync(1); });
  expect(singleSave).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    markdown: expect.stringContaining("Three card edits."),
  }));
  expect(prepare).not.toHaveBeenCalled();
  expect(commit).not.toHaveBeenCalled();
});

it("recovers an exact single-request Plan save after losing its reply", async () => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const {prepare, commit, singleSave} = mockPlanAutosave(record);
  singleSave.mockRejectedValueOnce(new TypeError("Plan save response lost"));
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByText("Saved", {exact: true})).toBeInTheDocument());
  const element = surface.querySelector(".ProseMirror") as HTMLElement & {editor: Editor};
  vi.useFakeTimers();
  await act(async () => { element.editor.commands.insertContent("The gate is now open. "); });
  await act(async () => { await vi.advanceTimersByTimeAsync(350); });
  expect(screen.getByRole("alert")).toHaveTextContent("Plan save response lost");
  expect(singleSave).toHaveBeenCalledOnce();
  const {markdown} = singleSave.mock.calls[0][0];
  const storageKey = `dmb:world-plan-local-draft:v2:${worldId}`;
  expect(JSON.parse(readSelectedPlanDraft(storageKey)!)).toMatchObject({
    pending_write: {phase: "prepare", single_request: true, base_revision: 7, markdown},
  });
  const saved = { ...record, revision: 9, content_status: "committed" as const };
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v2", record: saved, markdown,
    content_sha256: "c".repeat(64), file_fingerprint: "postgres", file_exists: true, loaded_revision: 9,
  });
  vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue({
    schema_version: "dmb_workspace_committed_revision_v2", scope_mode: "world",
    world_id: worldId, campaign_id: null, kind: "plan", status: "active", title: record.title,
    document_id: record.document_id, object_revision: 9, revision_n: 5,
    work_revision_id: "00000000-0000-4000-8000-000000000005", markdown, content_sha256: "c".repeat(64),
    has_divergent_working_copy: false, target_relpath: record.target_relpath,
  });
  fireEvent.click(screen.getByRole("button", {name: "Retry save"}));
  await act(async () => { await vi.advanceTimersByTimeAsync(0); });
  expect(screen.getByText("Saved", {exact: true})).toBeInTheDocument();
  expect(JSON.parse(readSelectedPlanDraft(storageKey)!)).toMatchObject({
    pending_write: null, clean: true, revision: 9, markdown,
  });
  expect(singleSave).toHaveBeenCalledOnce();
  expect(prepare).not.toHaveBeenCalled();
  expect(commit).not.toHaveBeenCalled();
});

it.each([false,true])("keeps edits made during an in-flight autosave dirty and saves them afterward (unfinished %s)", async unfinished => {
  const record = mockSavedPlanForAgent();
  let releaseFirstCommit!: (value: Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>) => void;
  const firstCommit = new Promise<Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>>((resolve) => {
    releaseFirstCommit = resolve;
  });
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async (request) => ({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: request.title!,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: request.expected_revision + 1,
    file_exists: true,
    writer_ok: true,
    writer_confirm_token: `autosave-${request.expected_revision}`,
    warnings: [],
    diagnostics: [],
  }));
  let commitCalls = 0;
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockImplementation(async (request) => {
    commitCalls += 1;
    if (commitCalls === 1) return firstCommit;
    return {
      schema_version: "dmb_tiptap_markdown_write_commit_v2",
      scope_mode: "world",
      world_id: worldId,
      document_id: record.document_id,
      title: request.title,
      target_relpath: record.target_relpath!,
      target_display_path: record.target_relpath!,
      registry_revision: request.expected_revision,
      committed_revision: request.expected_revision,
      committed_record: { ...record, title: request.title, revision: request.expected_revision, updated_at: "2026-10-18T16:31:00Z" },
      normalized_content_sha256: "d".repeat(64),
      writer_ok: true,
      writer_phase: "commit",
      diagnostics: [],
    };
  });
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const editorSurface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByText("Saved", { exact: true })).toBeInTheDocument());

  vi.useFakeTimers();
  const editor = editorSurface.querySelector("[contenteditable]")!;
  fireEvent.input(editor, { target: { textContent: "First autosave snapshot." } });
  await act(async () => { await vi.advanceTimersByTimeAsync(700); });
  expect(prepare).toHaveBeenCalledTimes(1);
  expect(commit).toHaveBeenCalledTimes(1);

  fireEvent.input(editorSurface.querySelector("[contenteditable]")!, {
    target: { textContent: "Newer edit while the first save is pending." },
  });
  const live = (editor as HTMLElement & {editor:Editor}).editor;
  if (unfinished) {
    await act(async () => {});
    expect(live.getText()).toContain("Newer edit");
    act(() => { live.commands.insertContentAt(live.state.doc.content.size - 1, {type:"hardBreak"}); });
    expect(live.state.doc.lastChild?.lastChild?.type.name).toBe("hardBreak");
  }
  await act(async () => releaseFirstCommit({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: record.title,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: 8,
    committed_revision: 8,
    committed_record: { ...record, revision: 8, updated_at: "2026-10-18T16:30:00Z" },
    normalized_content_sha256: "c".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  }));
  expect(editorSurface).toHaveTextContent("Newer edit while the first save is pending.");
  if (unfinished) {
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(prepare).toHaveBeenCalledTimes(1);
    const draft = JSON.parse(readSelectedPlanDraft(worldPlanLocalDraftKey(worldId))!);
    expect(draft.visual_draft.doc).toEqual(live.getJSON());
    expect(draft.clean).toBe(false);
    act(() => { live.commands.insertContentAt(live.state.doc.content.size - 1, "Next line."); });
  }
  expect(screen.getByTestId("world-plan-surface-context").querySelector('[data-save-state="unsaved"]')).toBeInTheDocument();

  await act(async () => { await vi.advanceTimersByTimeAsync(700); });
  expect(prepare).toHaveBeenCalledTimes(2);
  expect(prepare.mock.calls[1]![0].markdown).toContain("Newer edit while the first save is pending.");
  expect(commit).toHaveBeenCalledTimes(2);
  expect(document.querySelector(".durable-save-status time")).toHaveAttribute(
    "dateTime",
    "2026-10-18T16:31:00.000Z",
  );
});

it.each(["in flight", "before debounce", "new Plan", "newer edit", "failed save", "wrong receipt", "other tab during prepare", "other tab during commit", "other tab lost receipt"])("keeps Plan selection fenced during autosave - %s", async scenario => {
  const firstId = "autosave-switch-a";
  const secondId = "autosave-switch-b";
  const firstRecord = worldPlanRecord(firstId, worldId, 7);
  firstRecord.title = "Of Conks Session Plan";
  const secondRecord = worldPlanRecord(secondId, worldId, 11);
  secondRecord.title = "Second Plan";
  const firstMarkdown = "# First Plan\n";
  const secondMarkdown = "# Second Plan\n";
  mockSavedPlanForAgent(firstId, 7, 7, firstMarkdown);
  vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockImplementation(async (id) => id === secondId ? secondRecord : firstRecord);
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [firstRecord, secondRecord],
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockImplementation(async (id) => {
    const record = id === secondId ? secondRecord : firstRecord;
    return {
      schema_version: "dmb_workspace_document_snapshot_v2",
      record,
      markdown: id === secondId ? secondMarkdown : firstMarkdown,
      content_sha256: id === secondId ? "e".repeat(64) : "f".repeat(64),
      file_fingerprint: "postgres",
      file_exists: true,
      loaded_revision: record.revision,
    };
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanCommittedRevision").mockImplementation(async (id) => {
    const record = id === secondId ? secondRecord : firstRecord;
    const markdown = id === secondId ? secondMarkdown : firstMarkdown;
    return {
      schema_version: "dmb_workspace_committed_revision_v2",
      scope_mode: "world",
      world_id: worldId,
      campaign_id: null,
      document_id: id,
      kind: "plan",
      title: record.title,
      status: "active",
      object_revision: record.revision,
      work_revision_id: `work-revision-${id}`,
      revision_n: 4,
      markdown,
      content_sha256: id === secondId ? "e".repeat(64) : "f".repeat(64),
      has_divergent_working_copy: false,
      target_relpath: record.target_relpath!,
    };
  });
  let resolveCommit!: (value: Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>) => void;
  const pendingCommit = new Promise<Awaited<ReturnType<typeof liveApi.commitWorldOwnedPlanMarkdownWrite>>>((resolve) => {
    resolveCommit = resolve;
  });
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  const otherDraft = JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: secondId, title: "Unpublished B", markdown: "Only for B", revision: 11, edit_generation: 55,
  });
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async (request) => ({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: firstId,
    title: request.title!,
    target_relpath: firstRecord.target_relpath!,
    target_display_path: firstRecord.target_relpath!,
    registry_revision: 8,
    file_exists: true,
    writer_ok: true,
    writer_confirm_token: "switch-pending-save",
    warnings: [],
    diagnostics: [],
  }));
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockReturnValue(pendingCommit);
  const mounted = render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${firstId}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const firstEditor = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue("Of Conks Session Plan"));
  await chooseAdventure(firstId);
  vi.useFakeTimers();
  fireEvent.input(firstEditor.querySelector("[contenteditable]")!, {
    target: { textContent: "First Plan edited before switching." },
  });
  await act(async () => { await vi.advanceTimersByTimeAsync(1); });
  const switchPlan = () => chooseAdventure(secondId);
  if (scenario === "failed save" || scenario === "other tab lost receipt") commit.mockRejectedValueOnce(new Error("Lost receipt"));
  await act(async () => {
    if (scenario.startsWith("other tab")) {
      fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
      if (scenario !== "other tab during commit") localStorage.setItem(key, otherDraft);
      return;
    }
    if (scenario === "in flight") await vi.advanceTimersByTimeAsync(700);
  });
  if (scenario === "in flight") {
    expect(screen.getByLabelText("Load Adventure")).toBeDisabled();
  } else if (!scenario.startsWith("other tab")) {
    if (scenario === "new Plan") fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
    else await switchPlan();
    await act(async () => {});
  }
  expect(prepare).toHaveBeenCalledTimes(1);
  expect(commit).toHaveBeenCalledTimes(1);
  if (scenario === "other tab lost receipt") {
    expect(localStorage.getItem(key)).toBe(otherDraft);
    expect(JSON.parse(localStorage.getItem(planDocumentDraftKey(key, firstId))!).pending_write.phase).toBe("commit");
    mounted.unmount();
    vi.useRealTimers();
    render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
    await screen.findByRole("button", { name: "Retry save" });
    expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("First Plan edited before switching.");
    expect(JSON.parse(localStorage.getItem(planDocumentDraftKey(key, secondId))!)).toMatchObject(JSON.parse(otherDraft));
    return;
  }
  if (scenario === "failed save") {
    expect(screen.getByText("Lost receipt")).toBeInTheDocument();
    await switchPlan();
    expect(screen.getByLabelText("Adventure title")).toHaveValue(firstRecord.title);
    expect(commit).toHaveBeenCalledTimes(1);
    return;
  }
  expect(screen.getByLabelText("Adventure title")).toHaveValue("Of Conks Session Plan");
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("First Plan edited before switching.");
  if (scenario === "other tab during prepare") expect(readSelectedPlanDraft(key)).toBe(otherDraft);
  if (scenario === "newer edit" || scenario === "other tab during commit") fireEvent.change(screen.getByLabelText("Adventure title"), { target: { value: "Still editing" } });
  if (scenario === "other tab during commit") {
    localStorage.setItem(planDocumentDraftKey(key, secondId), otherDraft);
    localStorage.setItem(key, `plan:${secondId}`);
  }
  await act(async () => resolveCommit({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: scenario === "wrong receipt" ? secondId : firstId,
    title: "Of Conks Session Plan",
    target_relpath: firstRecord.target_relpath!,
    target_display_path: firstRecord.target_relpath!,
    registry_revision: 8,
    committed_revision: 8,
    committed_record: { ...firstRecord, revision: 8, updated_at: "2026-10-18T16:40:00Z" },
    normalized_content_sha256: "a".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  }));
  if (scenario.startsWith("other tab")) {
    expect(screen.getByLabelText("Adventure title")).toHaveValue(scenario.endsWith("commit") ? "Still editing" : firstRecord.title);
    expect(readSelectedPlanDraft(key)).toBe(otherDraft);
    return;
  }
  if (scenario === "wrong receipt") {
    expect(screen.getByText(/Commit receipt did not preserve/)).toBeInTheDocument();
    expect(screen.getByLabelText("Load Adventure")).toHaveValue(firstId);
    const retained = JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`) ?? "null");
    expect(retained.document_id).toBe(firstId);
    expect(retained.pending_write.markdown).toContain("First Plan edited before switching.");
    return;
  }
  if (scenario === "new Plan") {
    expect(screen.getByLabelText("Adventure title")).toHaveValue("");
    return;
  }
  if (scenario === "newer edit") {
    expect(screen.getByLabelText("Adventure title")).toHaveValue("Still editing");
    return;
  }
  if (scenario === "in flight") {
    expect(screen.getByText("Saved", { exact: true })).toBeInTheDocument();
    await switchPlan();
    await act(async () => {});
  }
  expect(screen.getByLabelText("Adventure title")).toHaveValue("Second Plan");
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent("Second Plan");
  expect(document.querySelector(".durable-save-status time")).toHaveAttribute(
    "dateTime",
    "2026-01-01T00:00:00.000Z",
  );
});

it("pauses autosave after an uncertain commit and preserves the draft for explicit recovery", async () => {
  const record = mockSavedPlanForAgent();
  const submitted = "Keep this draft until the receipt is understood.";
  const latest = "Keep this newer edit after recovery.";
  const initialSnapshot = {
    schema_version: "dmb_workspace_document_snapshot_v2" as const,
    record,
    markdown: savedAgentPlanText,
    content_sha256: "b".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: record.revision,
  };
  const recoveredRecord = { ...record, revision: 8, updated_at: "2026-10-18T16:45:00Z" };
  let snapshotCalls = 0;
  let uncertainMarkdown = submitted;
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockImplementation(async () => {
    snapshotCalls += 1;
    if (snapshotCalls === 1) return initialSnapshot;
    return {
      schema_version: "dmb_workspace_document_snapshot_v2",
      record: recoveredRecord,
      markdown: uncertainMarkdown,
      content_sha256: "c".repeat(64),
      file_fingerprint: "postgres",
      file_exists: true,
      loaded_revision: 8,
    };
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanCommittedRevision").mockImplementation(async () => ({
    schema_version: "dmb_workspace_committed_revision_v2",
    scope_mode: "world",
    world_id: worldId,
    campaign_id: null,
    document_id: record.document_id,
    kind: "plan",
    title: record.title,
    status: "active",
    object_revision: 8,
    work_revision_id: "work-revision-uncertain-commit",
    revision_n: 5,
    markdown: uncertainMarkdown,
    content_sha256: "c".repeat(64),
    has_divergent_working_copy: false,
    target_relpath: record.target_relpath!,
  }));
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async (request) => {
    if (request.expected_revision === 7) uncertainMarkdown = request.markdown;
    return {
      schema_version: "dmb_tiptap_markdown_write_prepare_v2",
      scope_mode: "world",
      world_id: worldId,
      document_id: record.document_id,
      title: request.title!,
      target_relpath: record.target_relpath!,
      target_display_path: record.target_relpath!,
      registry_revision: request.expected_revision + 1,
      file_exists: true,
      writer_ok: true,
      writer_confirm_token: `uncertain-autosave-${request.expected_revision}`,
      warnings: [],
      diagnostics: [],
    };
  });
  let commitCalls = 0;
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockImplementation(async (request) => {
    commitCalls += 1;
    if (commitCalls === 1) throw new Error("Commit response uncertain");
    return {
      schema_version: "dmb_tiptap_markdown_write_commit_v2",
      scope_mode: "world",
      world_id: worldId,
      document_id: record.document_id,
      title: request.title,
      target_relpath: record.target_relpath!,
      target_display_path: record.target_relpath!,
      registry_revision: request.expected_revision,
      committed_revision: request.expected_revision,
      committed_record: { ...record, title: request.title, revision: request.expected_revision, updated_at: "2026-10-18T16:50:00Z" },
      normalized_content_sha256: "d".repeat(64),
      writer_ok: true,
      writer_phase: "commit",
      diagnostics: [],
    };
  });
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const editorSurface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByText("Saved", { exact: true })).toBeInTheDocument());

  vi.useFakeTimers();
  fireEvent.input(editorSurface.querySelector("[contenteditable]")!, {
    target: { textContent: submitted },
  });
  await act(async () => { await vi.advanceTimersByTimeAsync(700); });
  expect(screen.getByRole("alert")).toHaveTextContent("Commit response uncertain");
  expect(prepare).toHaveBeenCalledTimes(1);
  expect(commit).toHaveBeenCalledTimes(1);
  expect(JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)!).markdown)
    .toContain(submitted);
  expect(document.querySelector('[data-save-state="needs-attention"]')).toBeInTheDocument();

  await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
  expect(prepare).toHaveBeenCalledTimes(1);
  expect(commit).toHaveBeenCalledTimes(1);

  fireEvent.input(screen.getByTestId("world-owned-plan-markdown-editor").querySelector("[contenteditable]")!, {
    target: { textContent: latest },
  });
  expect(screen.getByRole("button", { name: "Retry save" })).toBeInTheDocument();
  expect(document.querySelector('[data-save-state="needs-attention"]')).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("Commit response uncertain");
  await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
  expect(prepare).toHaveBeenCalledTimes(1);
  expect(commit).toHaveBeenCalledTimes(1);

  fireEvent.click(screen.getByRole("button", { name: "Retry save" }));
  await act(async () => {
    await vi.runOnlyPendingTimersAsync();
    for (let index = 0; index < 12; index += 1) await Promise.resolve();
  });
  expect(prepare).toHaveBeenCalledTimes(2);
  expect(prepare.mock.calls[1]![0].markdown).toContain(latest);
  expect(commit).toHaveBeenCalledTimes(2);
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toHaveTextContent(latest);
  expect(screen.getByText("Saved", { exact: true })).toBeInTheDocument();
  expect(document.querySelector(".durable-save-status time")).toHaveAttribute(
    "dateTime",
    "2026-10-18T16:50:00.000Z",
  );
});

it("autosaves exact Markdown source with preserved metadata and card IDs across view switching", async () => {
  const envelope="---\r\ntitle: Kept metadata\r\n---\r\n";
  const body=twoScenePlanMarkdown + "\n> [!READ-ALOUD]\n> The boardwalk crosses dark water.\n";
  const record = mockSavedPlanForAgent(savedAgentPlanId,7,7,envelope+twoScenePlanMarkdown);
  const committedAt = "2026-10-18T16:30:00Z";
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async (request) => ({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: request.title!,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: request.expected_revision + 1,
    file_exists: true,
    writer_ok: true,
    writer_confirm_token: "autosave-token",
    warnings: [],
    diagnostics: [],
  }));
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockImplementation(async (request) => ({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: record.document_id,
    title: request.title,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: request.expected_revision,
    committed_revision: request.expected_revision,
    committed_record: { ...record, title: request.title, revision: request.expected_revision, updated_at: committedAt },
    normalized_content_sha256: "c".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  }));
  const postGraph = vi.spyOn(liveApi, "postWorldGraphProjection");
  const postTurn = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
  render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}>
      <VerifiedPlanPage />
    </SelectedWorldProvider>,
  );
  const editorSurface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByText("Saved", { exact: true })).toBeInTheDocument());

  const oldBold=capturedPlanControls().bold;
  fireEvent.click(screen.getByRole("button",{name:"Edit Markdown source",exact:true}));
  act(()=>oldBold());
  expect(screen.getByRole("button",{name:"Bold",exact:true})).toBeDisabled();
  const source=screen.getByRole("textbox",{name:"Plan Markdown"});
  expect(source).toHaveValue(twoScenePlanMarkdown);
  fireEvent.click(screen.getByText("Markdown help",{exact:true}));
  expect(screen.getByText("Read Aloud block",{exact:true})).toBeInTheDocument();
  expect(prepare).not.toHaveBeenCalled();
  vi.useFakeTimers();
  fireEvent.change(source,{target:{value:body}});
  fireEvent.click(screen.getByRole("button",{name:"Return to editor",exact:true}));
  expect(editorSurface).toHaveTextContent("The boardwalk crosses dark water.");
  fireEvent.click(screen.getByRole("button",{name:"Edit Markdown source",exact:true}));
  expect(screen.getByRole("textbox",{name:"Plan Markdown"})).toHaveValue(body);
  await act(async () => { await vi.advanceTimersByTimeAsync(699); });
  expect(prepare).not.toHaveBeenCalled();

  await act(async () => { await vi.advanceTimersByTimeAsync(1); });
  expect(prepare).toHaveBeenCalledTimes(1);
  expect(prepare).toHaveBeenCalledWith(expect.objectContaining({
    world_id: worldId,
    document_id: record.document_id,
    markdown: envelope+body,
  }));
  expect(commit).toHaveBeenCalledTimes(1);
  expect(screen.getByText("Saved", { exact: true })).toBeInTheDocument();
  expect(document.querySelector(".durable-save-status time")).toHaveAttribute(
    "dateTime",
    "2026-10-18T16:30:00.000Z",
  );
  expect(postGraph).not.toHaveBeenCalled();
  expect(postTurn).not.toHaveBeenCalled();
});


it.each([983, 4903, 14703])("reuses the validated parse for 20 consecutive accepted edits of a %s-word Plan under StrictMode", async words => {
  const text = "# Synthetic parsing acceptance\n\n" + Array.from({ length: words }, (_, i) => `word${i}`).join(" ") + "\n";
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, text);
  const imports = vi.spyOn(markdownImporter, "markdownToTiptapDoc");
  render(<StrictMode><SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}><VerifiedPlanPage /></SelectedWorldProvider></StrictMode>);
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(surface.querySelector(".ProseMirror")).toHaveTextContent("word0"));
  const editor = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
  await act(async () => { editor.commands.insertContentAt(editor.state.doc.content.size - 1, " warmup"); });
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  imports.mockClear();
  const start = performance.now();
  for (let i = 0; i < 20; i++) {
    await act(async () => { editor.commands.insertContentAt(editor.state.doc.content.size - 1, ` acceptance${i}`); });
  }
  const elapsed = performance.now() - start;
  const accepted = imports.mock.calls.filter(([source]) => source.includes("acceptance"));
  console.log(JSON.stringify({ measurement: "Plan accepted-edit parse reuse", words, edits: 20, imports: accepted.length, synthetic_dom_ms: elapsed }));
  expect(accepted).toHaveLength(20);
  expect(surface).toHaveTextContent("acceptance19");
  const recovery = JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`) ?? "null");
  expect(recovery.markdown).toContain("acceptance19");
  const last = accepted.at(-1)!;
  expect(markdownImporter.markdownToTiptapDoc(recovery.markdown)).toEqual(imports.mock.results[imports.mock.calls.indexOf(last)]!.value);
});


it.each(["warning", "throw"])("keeps visual edits across a conversion %s and reload, and resumes autosave", async mode => {
  const record = mockSavedPlanForAgent();
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Offline"));
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  window.history.replaceState({}, "", location);
  const open = () => render(<StrictMode><SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider></StrictMode>);
  const first = open();
  const active = async () => {
    const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
    await waitFor(() => expect(surface).toHaveTextContent("The keeper waits beneath the black arch."));
    return (surface.querySelector(".ProseMirror") as HTMLElement & { editor: Editor }).editor;
  };
  const editor = await active();
  const key = worldPlanLocalDraftKey(worldId);
  const draft = () => JSON.parse(readSelectedPlanDraft(key)!);
  const before = draft().markdown;
  vi.spyOn(defaultMarkdownDocumentAdapter, "exportMarkdown").mockImplementationOnce(() => {
    if (mode === "throw") throw new Error("Conversion failed.");
    return "# Plan\n\n<div>Cannot preserve this HTML</div>\n";
  });
  act(() => { editor.commands.insertContentAt(editor.state.doc.content.size - 1, " Still here."); });
  expect(await active()).toBe(editor);
  expect(draft().markdown).toBe(before);
  expect(draft().visual_draft.doc).toEqual(editor.getJSON());
  expect(screen.queryByText(/reverted/)).toBeNull();
  first.unmount();
  open();
  const restored = await active();
  expect(restored.getText()).toContain("Still here.");
  expect(prepare).not.toHaveBeenCalled();
  act(() => { restored.commands.insertContentAt(restored.state.doc.content.size - 1, " And now saved."); });
  await waitFor(() => expect(prepare).toHaveBeenCalledOnce(), {timeout:2500});
  expect(prepare.mock.calls[0]![0].markdown).toContain("Still here. And now saved.");
  expect(draft().visual_draft).toBeFalsy();
  expect(draft().markdown).toContain("Still here. And now saved.");
});

it.each(["reload", "new", "rejected"])("reopens an unfinished visual edit on the first blank card after %s", async mode => {
  mockSavedPlanForAgent();
  const location = `/plan?world=${worldId}`;
  window.history.replaceState({}, "", location);
  const open = () => render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  const first = open();
  const current = async () => {
    const paper = await screen.findByRole("region", {name:"Focused card"});
    return (paper.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
  };
  const editor = await current();
  act(() => { editor.commands.insertContentAt(editor.state.doc.content.size - 1, [{type:"text", text:"First line."}, {type:"hardBreak"}]); });
  const expected = editor.getJSON();
  if (mode === "new") {
    fireEvent.click(screen.getByRole("button", {name:"New Adventure"}));
    await waitFor(() => expect(screen.queryByText("First line.")).toBeNull());
    act(() => window.history.back());
    await screen.findByText("First line.");
  } else if (mode === "rejected") {
    first.unmount();
    const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
    const snapshot = await read(savedAgentPlanId);
    read.mockResolvedValueOnce({...snapshot, record:{...snapshot.record,world_id:"other"}});
    window.history.replaceState({}, "", location + "&documentId=rejected");
    render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
    await screen.findByText("Couldn’t load Adventure");
    fireEvent.click(screen.getByRole("button",{name:"New Adventure"}));
    await screen.findByText("First line.");
    fireEvent.click(screen.getByRole("button", {name:"New Adventure"}));
    await waitFor(() => expect(screen.queryByText("First line.")).toBeNull());
    act(() => window.history.back());
    await screen.findByText("First line.");
  } else {
    first.unmount();
    open();
  }
  const restored = await current();
  expect(restored.getJSON()).toEqual(expected);
  act(() => { restored.commands.insertContentAt(restored.state.doc.content.size - 1, "Second line."); });
  const stored = JSON.parse(readSelectedPlanDraft(worldPlanLocalDraftKey(worldId))!);
  expect(stored.visual_draft).toBeFalsy();
  expect(stored.markdown).toMatch(/First line.*Second line/s);
});

it("keeps unfinished visual edits when first creation is rejected and another draft is already active", async () => {
  const record = mockSavedPlanForAgent();
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  let reject!: (reason: Error) => void;
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockImplementation(() =>
    new Promise((_, fail) => { reject = fail; }));
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  const card = await screen.findByRole("region", {name:"Focused card"});
  const editor = (card.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
  act(() => { editor.commands.insertContent("First card."); });
  await waitFor(() => expect(create).toHaveBeenCalledOnce(), {timeout:2000});
  act(() => { editor.commands.insertContent([{type:"text", text:" Latest text."}, {type:"hardBreak"}]); });
  await act(async () => reject(new liveApi.LiveApiError("Already changed",409)));
  const draft = () => JSON.parse(readSelectedPlanDraft(worldPlanLocalDraftKey(worldId))!);
  expect(draft().uncertain_create_draft.visual_draft.doc).toEqual(editor.getJSON());
  await chooseAdventure(record.document_id);
  const restore = await screen.findByRole("button",{name:"Restore recovered draft into this Plan"});
  const surface = screen.getByTestId("world-owned-plan-markdown-editor");
  const active = (surface.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
  act(() => { active.commands.insertContentAt(active.state.doc.content.size - 1, {type:"hardBreak"}); });
  expect(restore).toBeDisabled();
  act(() => { active.commands.insertContentAt(active.state.doc.content.size - 1, "Continue"); });
  expect(restore).toBeEnabled();
  fireEvent.click(restore);
  await waitFor(() => expect(surface).toHaveTextContent("Latest text."));
  expect(draft().visual_draft.doc).toEqual(editor.getJSON());
});

it("keeps visual edits visible when browser draft storage fails", async () => {
  const record = mockSavedPlanForAgent();
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(surface).toHaveTextContent("The keeper waits"));
  const editor = (surface.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
  act(() => { editor.commands.insertContentAt(editor.state.doc.content.size - 1, [{type:"text",text:" Recover me."},{type:"hardBreak"}]); });
  const storage = vi.spyOn(Storage.prototype,"setItem").mockImplementation(() => {throw new Error("Full");});
  try {
    fireEvent.change(screen.getByLabelText("Adventure title"), {target:{value:"Updated title"}});
    expect(screen.getByRole("alert")).toHaveTextContent("Keep this tab open");
    expect(surface).toHaveTextContent("Recover me.");
  } finally { storage.mockRestore(); }
});

it.each(["direct", "picker"])("does not resurrect discarded recovery when returning to the first Plan via %s", async route => {
  const a = mockSavedPlanForAgent();
  const b = { ...a, document_id: "second-recovery", title: "Second Plan" };
  const original = await liveApi.getWorldOwnedPlanSnapshot(a.document_id);
  vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({ schema_version: "dmb_workspace_document_registry_v2", scope_mode: "world", world_id: worldId, records: [a,b] });
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockImplementation(async id => ({ ...original, record: id === b.document_id ? b : a }));
  localStorage.setItem(worldPlanLocalDraftKey(worldId), JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
    document_id: a.document_id, title: a.title, markdown: original.markdown, revision: a.revision,
    uncertain_create_draft: { title: "Lost", markdown: "Keep until discarded", edit_generation: 1 },
  }));
  if (route === "direct") window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${b.document_id}`);
  render(<SelectedWorldProvider locationSnapshot={window.location.href}><VerifiedPlanPage /></SelectedWorldProvider>);
  await screen.findByRole("button", { name: "Discard recovered draft" });
  if (route === "picker") await chooseAdventure(b.document_id);
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue(b.title));
  fireEvent.click(screen.getByRole("button", { name: "Discard recovered draft" }));
  await chooseAdventure(a.document_id);
  await waitFor(() => expect(screen.getByLabelText("Adventure title")).toHaveValue(a.title));
  expect(screen.queryByRole("button", { name: "Discard recovered draft" })).not.toBeInTheDocument();
});

it("restores unfinished visual edits only in their own adventure after switching", async () => {
  const bodyA = savedAgentPlanText.replace("\n", "\n\n");
  const a = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, bodyA); const b = { ...worldPlanRecord("parse-reuse-plan-b", worldId, 3), title: "Second Plan" };
  vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({ schema_version: "dmb_workspace_document_registry_v2", scope_mode: "world", world_id: worldId, records: [a, b] });
  const bodyB = "# Second Plan\n\n> [!READ-ALOUD]\n> A bell sounds above the water.\n";
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockImplementation(async id => ({ schema_version: "dmb_workspace_document_snapshot_v2", record: id === b.document_id ? b : a,
    markdown: id === b.document_id ? bodyB : bodyA, content_sha256: "b".repeat(64), file_fingerprint: "postgres", file_exists: true, loaded_revision: id === b.document_id ? 3 : 7 }));
  render(<StrictMode><SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${a.document_id}`}><VerifiedPlanPage /></SelectedWorldProvider></StrictMode>);
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(surface).toHaveTextContent("The keeper waits beneath the black arch."));
  const editor = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
  act(() => { editor.commands.insertContentAt(editor.state.doc.content.size - 1, [{type:"text",text:" Draft A."},{type:"hardBreak"}]); });
  await chooseAdventure(b.document_id);
  await waitFor(() => expect(surface).toHaveTextContent("A bell sounds above the water."));
  expect(surface).not.toHaveTextContent("Draft A.");
  await chooseAdventure(a.document_id);
  await waitFor(() => expect(surface).toHaveTextContent("Draft A."));
  const restored = (surface.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
  expect(restored.state.doc.lastChild?.lastChild?.type.name).toBe("hardBreak");
});

it("keeps unfinished visual edits on multiple cards until all can autosave", async () => {
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const save = vi.spyOn(liveApi, "savePlanEditor").mockRejectedValue(new Error("Offline"));
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  const paper = await screen.findByRole("region", {name:"Focused card"});
  const editor = (paper.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
  const end = (text:string) => {
    let pos = 0;
    editor.state.doc.forEach((node, start) => { if (node.textContent.includes(text)) pos = start + node.nodeSize - 1; });
    expect(pos).toBeGreaterThan(0);
    return pos;
  };
  act(() => { editor.commands.insertContentAt(end("keeper waits"), {type:"hardBreak"}); });
  fireEvent.click(screen.getByRole("button", {name:"Show card: Warehouse"}));
  act(() => { editor.commands.insertContentAt(end("lantern moves"), " New text in B."); });
  expect(save).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", {name:"Show card: Arrival"}));
  act(() => { editor.commands.insertContentAt(end("keeper waits"), "New text in A."); });
  await waitFor(() => expect(save).toHaveBeenCalledOnce(), {timeout:2500});
  expect(save.mock.calls[0]![0].markdown).toMatch(/New text in A.*### Warehouse.*New text in B/s);
});

it("imports the new Plan after switching identity and refuses the previous validated editor", async () => {
  const bodyA = savedAgentPlanText.replace("\n", "\n\n");
  const a = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, bodyA); const b = { ...worldPlanRecord("parse-reuse-plan-b", worldId, 3), title: "Second Plan" };
  vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({ schema_version: "dmb_workspace_document_registry_v2", scope_mode: "world", world_id: worldId, records: [a, b] });
  const bodyB = "# Second Plan\n\n> [!READ-ALOUD]\n> A bell sounds above the water.\n";
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockImplementation(async id => ({ schema_version: "dmb_workspace_document_snapshot_v2", record: id === b.document_id ? b : a,
    markdown: id === b.document_id ? bodyB : bodyA, content_sha256: "b".repeat(64), file_fingerprint: "postgres", file_exists: true, loaded_revision: id === b.document_id ? 3 : 7 }));
  const imports = vi.spyOn(markdownImporter, "markdownToTiptapDoc");
  render(<StrictMode><SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${a.document_id}`}><VerifiedPlanPage /></SelectedWorldProvider></StrictMode>);
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(surface).toHaveTextContent("The keeper waits beneath the black arch."));
  const editor = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
  await chooseAdventure(a.document_id);
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  await act(async () => { editor.commands.insertContentAt(editor.state.doc.content.size - 1, " Accepted in A only."); });
  await act(async () => { editor.commands.undo(); });
  imports.mockClear();
  await chooseAdventure(b.document_id);
  await act(async () => {});
  expect(surface).toHaveTextContent("A bell sounds above the water.");
  expect(surface).not.toHaveTextContent("Accepted in A only.");
  expect(imports.mock.calls.some(([source]) => source === bodyB)).toBe(true);
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;const savedB = readSelectedPlanDraft(key);
  imports.mockClear();
  await act(async () => { (editor.options.onUpdate as unknown as (event: { editor: typeof editor }) => void)({ editor }); });
  expect(readSelectedPlanDraft(key)).toBe(savedB);
  expect(imports).not.toHaveBeenCalled();
  expect(JSON.parse(savedB ?? "null").document_id).toBe(b.document_id);
  expect(localStorage.getItem(planDocumentDraftKey(key, a.document_id))).toBeNull();
});


it("hands a conversation image seed to the existing Plan Studio without changing the document", async () => {
  const record = mockSavedPlanForAgent();
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite");
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(planImageHostCapture.props?.imagePromptHost?.unavailableReason).toBeNull());
  const before = surface.textContent;
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  const draftBefore = readSelectedPlanDraft(key);
  const originalHost = planImageHostCapture.props.imagePromptHost;
  act(() => {
    expect(originalHost.open("Exact image prompt\nDark water.")).toBe(true);
    expect(originalHost.open("Must not replace the open draft")).toBe(false);
  });
  expect(screen.getByLabelText("Image Studio · Plan")).toBeInTheDocument();
  await screen.findByLabelText("Synthetic Image Studio");
  expect(mediaWizardCapture.props.initialPrompt).toBe("Exact image prompt\nDark water.");
  expect(planImageHostCapture.props.imagePromptHost.unavailableReason).toMatch(/Close the current/);
  expect(surface.textContent).toBe(before);
  expect(readSelectedPlanDraft(key)).toBe(draftBefore);
  expect(prepare).not.toHaveBeenCalled();
  expect(commit).not.toHaveBeenCalled();
});

it.each(["navbar", "View image library", "Generate an image"])("places an image from %s through the current Plan autosave", async entry => {
  const cards = entry !== "navbar";
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, twoScenePlanMarkdown);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}${cards ? "&view=cards" : ""}`;
  window.history.replaceState({}, "", location);
  const assetId = "ac6c15cc-8c68-4732-8ae2-d9f3f051393a";
  vi.spyOn(liveApi, "authenticatedApiFetch").mockResolvedValue({ response: Response.json({ asset_id: assetId, state: "ready" }), csrf: null, requestEpoch: 0 });
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Synthetic verification stops at the owning Plan writer"));
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite");
  render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await screen.findByRole("button", { name: "Toolbox", exact: true });
  if (cards) await screen.findByRole("region", { name: "Focused card" });
  const editor = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
  let clickedPosition = 0;
  editor.state.doc.descendants((node, position) => {
    if (node.isText && node.text?.startsWith("The keeper")) clickedPosition = position;
  });
  expect(clickedPosition).toBeGreaterThan(0);
  vi.spyOn(editor.view, "posAtCoords").mockReturnValue({ pos: clickedPosition, inside: 0 });
  if (cards) act(() => { editor.commands.setTextSelection(editor.state.doc.content.size - 1); });
  if (entry === "navbar") {
    await openPlanToolboxTab("Image Library");
    const studio = await screen.findByLabelText("Synthetic Image Studio");
    await openPlanToolboxTab("Image Library");
    expect(screen.getByLabelText("Synthetic Image Studio")).toBe(studio);
  } else {
    fireEvent.contextMenu(editor.view.dom, { clientX: 10, clientY: 10 });
    fireEvent.click(screen.getByRole("menuitem", { name: /Add image/ }));
    fireEvent.click(screen.getByRole("menuitem", { name: entry }));
  }
  expect(screen.getByLabelText("Image Studio · Plan")).toBeInTheDocument();
  await screen.findByLabelText("Synthetic Image Studio");
  expect(mediaWizardCapture.props.initialView).toBe(entry === "Generate an image" ? "create" : "library");
  expect(mediaWizardCapture.props.directPlacement).toBe(entry !== "navbar");
  const abort = new AbortController();
  const placing = mediaWizardCapture.props.onChoose({ asset_id: assetId, state: "ready" }, { prompt: "Saved map" }, { mode: "click", signal: abort.signal });
  if (entry === "navbar") fireEvent.pointerUp(editor.view.dom, { clientX: 10, clientY: 10 });
  await act(async () => { await placing; });
  expect(screen.queryByLabelText("Image Studio · Plan")).not.toBeInTheDocument();
  const key = `dmb:world-plan-local-draft:v2:${worldId}`;
  const draft = JSON.parse(readSelectedPlanDraft(key) ?? "null");
  expect(draft.document_id).toBe(record.document_id);expect(draft.markdown).toContain(`dmb-media:${assetId}`);
  expect(draft.markdown).toContain("The keeper waits beneath the black arch.");
  expect(draft.markdown.indexOf("The keeper")).toBeLessThan(draft.markdown.indexOf(`dmb-media:${assetId}`));
  expect(draft.markdown.indexOf(`dmb-media:${assetId}`)).toBeLessThan(draft.markdown.indexOf("### Warehouse"));
  await waitFor(() => expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ world_id: worldId, document_id: record.document_id, markdown: expect.stringContaining(`dmb-media:${assetId}`) })));
  expect(commit).not.toHaveBeenCalled();
});

it("disables Plan deletion immediately when an authored edit is not saved", async () => {
  const record = mockSavedPlanForAgent();
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  const surface = await screen.findByTestId("world-owned-plan-markdown-editor");
  await waitFor(() => expect(screen.getByRole("button",{name:"Delete",exact:true})).toBeEnabled());
  const editor = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
  vi.useFakeTimers({toFake:["setTimeout","clearTimeout"]});
  await act(async () => { editor.commands.insertContentAt(editor.state.doc.content.size - 1," Unsaved trash guard witness."); });
  expect(screen.getByRole("button",{name:"Delete",exact:true})).toBeDisabled();
  expect(screen.queryByRole("button",{name:"Trash",exact:true})).not.toBeInTheDocument();
});

it("manually edits scoped Cards in the same Plan editor and writer, preserves siblings and invalidates media on ABA navigation", async () => {
  const source = `---
private_key: retained-fixture-only
---

<!-- dmb-playable-element:v2 kind=beat id=beat:road beat_kind=spine -->
## Road
Keep watch.
<!-- dmb-playable-element:v2 kind=scene id=scene:a -->
### Alpha
First body.
<!-- dmb-playable-element:v2 kind=scene id=scene:b -->
### Beta
Second body.
`;
  const record=mockSavedPlanForAgent(savedAgentPlanId,7,7,source);
  const prepare=vi.spyOn(liveApi,"prepareTiptapMarkdownWrite").mockRejectedValue(new Error("Stop at canonical writer"));
  const assetId="ac6c15cc-8c68-4732-8ae2-d9f3f051393a";
  vi.spyOn(liveApi,"authenticatedApiFetch").mockResolvedValue({response:Response.json({asset_id:assetId,state:"ready"}),csrf:null,requestEpoch:0});
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${record.document_id}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  const surface=await screen.findByTestId("world-owned-plan-markdown-editor");
 await waitFor(()=>expect(surface).toHaveTextContent("First body."));
  const dom=surface.querySelector(".ProseMirror") as HTMLElement & {editor:import("@tiptap/core").Editor};
  const editor=dom.editor;
  const before=editor.getJSON();
  await waitFor(()=>expect(screen.getByTestId("world-plan-document-view")).not.toHaveAttribute("hidden"));
  expect(editor.getJSON()).toEqual(before);expect(prepare).not.toHaveBeenCalled();
  expect(screen.queryByText("Plan and Agent details")).not.toBeInTheDocument();
  const {planCardRange}=await import("./planCardEditing");
  await openPlanToolboxTab("Image Library");
  await screen.findByLabelText("Synthetic Image Studio");
  vi.spyOn(editor.view,"posAtCoords").mockReturnValue({pos:planCardRange(editor.state.doc,"scene:a")!.from+1,inside:0});
  const placing=mediaWizardCapture.props.onChoose({asset_id:assetId,state:"ready"},{prompt:"Saved map"},{mode:"click",signal:new AbortController().signal});
  fireEvent.click(screen.getByRole("button",{name:"Show card: Beta"}));
  fireEvent.click(screen.getByRole("button",{name:"Show card: Alpha"}));
  fireEvent.pointerUp(editor.view.dom,{clientX:10,clientY:10});
  await act(async()=>{await expect(placing).rejects.toThrow(/changed|again/i);});
  expect(editor.getJSON()).toEqual(before);
  const freshPlacement=mediaWizardCapture.props.onChoose({asset_id:assetId,state:"ready"},{prompt:"Saved map"},{mode:"click",signal:new AbortController().signal});
  fireEvent.pointerUp(editor.view.dom,{clientX:10,clientY:10});
  await act(async()=>{await freshPlacement;});
  expect(JSON.stringify(editor.getJSON())).toContain(assetId);
  expect((surface.querySelector(".ProseMirror") as typeof dom).editor, screen.queryAllByRole("alert").map(e=>e.textContent).join(" | ")).toBe(editor);
  const a=planCardRange(editor.state.doc,"scene:a")!;
  let bodyPosition=a.from+1;editor.state.doc.descendants((node,pos)=>{if(node.type.name==="paragraph" && node.textContent==="First body.") bodyPosition=pos+1;});
  const scans = vi.spyOn(markdownSafety, "markdownDraftIssues");
  const serialize = vi.spyOn(defaultMarkdownDocumentAdapter, "exportMarkdown");
  const previous = JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)!);
  const imports = vi.spyOn(markdownImporter, "markdownToTiptapDoc");
  await act(async()=>{editor.commands.insertContentAt(bodyPosition,"Card edit. ");});
  const draft = JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)!);
  expect(draft.markdown).toContain("Card edit.");
  const editedDocument = serialize.mock.calls[0]![0];
  expect(scans.mock.calls.filter(([doc]) => doc === editedDocument)).toHaveLength(1);
  expect(previous.markdown).toContain("First body.");
  expect(imports.mock.calls.filter(([source]) => source === previous.markdown)).toHaveLength(0);
  expect(imports.mock.calls.filter(([source]) => source === draft.markdown)).toHaveLength(1);
  const safe=editor.getJSON();
  await act(async()=>{editor.view.dispatch(editor.state.tr.insertText("outside",editor.state.doc.content.size-1));});
  expect(editor.getJSON()).toEqual(safe);
  expect(screen.getByText(/This change reaches outside/)).toBeInTheDocument();
  await waitFor(()=>expect(prepare).toHaveBeenCalledWith(expect.objectContaining({document_id:record.document_id,markdown:expect.stringContaining("Card edit.")})));
  expect(prepare.mock.calls[0]![0].markdown.split("<!-- dmb-playable-element:v2 kind=scene id=scene:b -->")[1]).toBe(source.split("<!-- dmb-playable-element:v2 kind=scene id=scene:b -->")[1]);
  expect(prepare.mock.calls[0]![0].markdown.match(/private_key: retained-fixture-only/g)).toHaveLength(1);

  expect((surface.querySelector(".ProseMirror") as typeof dom).editor).toBe(editor);
  expect((surface.querySelector(".ProseMirror") as typeof dom).editor).toBe(editor);
  expect(editor.getJSON()).toEqual(safe);
});

it("opens playable material on a card with Contents and without mode toggles", async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
  render(<SelectedWorldProvider locationSnapshot={`/adventure?world=${worldId}&documentId=${savedAgentPlanId}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  const scene = await screen.findByRole("region", { name: "Focused card" });
  const editor = within(scene).getByTestId("world-owned-plan-markdown-editor");
  expect(screen.getByRole("navigation", { name: "Contents" })).toBeVisible();
  const controls = within(screen.getByRole("group", { name: "Adventure controls" }));
  expect(controls.getByRole("navigation", { name: "Card navigation" })).toBeVisible();
  expect(controls.getAllByRole("button", { name: "Save Adventure" })).toHaveLength(1);
  for (const name of ["Cards", "Context", "Add a choice"]) {
    expect(controls.queryByRole("button", { name, exact: true })).not.toBeInTheDocument();
  }
  fireEvent.click(controls.getByRole("button", { name: "Next card" }));
  expect(within(await screen.findByRole("region", { name: "Focused card" })).getByTestId("world-owned-plan-markdown-editor")).toBe(editor);
  expect(prepare).not.toHaveBeenCalled();
});

it("browses Cards with reader arrows while retaining the mounted editor and local draft",async()=>{
 mockSavedPlanForAgent(savedAgentPlanId,7,7,currentTwoScenePlanMarkdown);
 const prepare=vi.spyOn(liveApi,"prepareTiptapMarkdownWrite");
 render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><VerifiedPlanPage /></SelectedWorldProvider>);
 const surface=await screen.findByTestId("world-owned-plan-markdown-editor");
 await waitFor(()=>expect(surface).toHaveTextContent("A lantern moves behind"));
 expect(screen.getByRole("navigation",{name:"Card navigation"})).toBeVisible();
 const dom=surface.querySelector(".ProseMirror") as HTMLElement & {editor:import("@tiptap/core").Editor};const editor=dom.editor;
 vi.useFakeTimers({toFake:["setTimeout","clearTimeout"]});
 await act(async()=>{editor.commands.insertContent("Local card draft. ");});
 const draft=editor.getJSON();
 expect(screen.getByRole("button",{name:"Previous card",exact:true})).toBeDisabled();
 fireEvent.click(screen.getByRole("button",{name:"Next card",exact:true}));
 expect(screen.getByRole("button",{name:"Show card: Warehouse"})).toHaveAttribute("aria-current","true");
 expect(screen.getByRole("button",{name:"Next card",exact:true})).toBeDisabled();
 fireEvent.click(screen.getByRole("button",{name:"Previous card",exact:true}));
 expect(screen.getByRole("button",{name:"Show card: Arrival"})).toHaveAttribute("aria-current","true");
 expect((surface.querySelector(".ProseMirror") as typeof dom).editor).toBe(editor);
 expect(editor.getJSON()).toEqual(draft);
 expect(JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)??"null").markdown).toContain("Local card draft.");
 expect(prepare).not.toHaveBeenCalled();
});

it("publishes Rules Lawyer from the actual native managed Plan and preserves writer draft, selection and undo", async () => {
  mockSavedPlanForAgent();
  const catalog = vi.spyOn(liveApi, "getRulesCatalog").mockResolvedValue({ schema: "dmb_rules_catalog_v1", sources: [{ corpus: "a".repeat(64), available: true, ruleset_id: "dnd_2024", title: "SRD", coverage: "One section only.", unit_count: 1 }] });
  const rulesText = "A creature cannot willingly end a move in occupied space.";
  const hit = { corpus: "a".repeat(64), citation_id: "b".repeat(64), ruleset_id: "dnd_2024", unit_id: "c".repeat(64), text_sha256: createHash("sha256").update(rulesText).digest("hex"), section: "Occupancy", source_title: "SRD", source_uri: "https://example.invalid/srd.pdf", source_sha256: "d".repeat(64), page_fingerprint: "e".repeat(64), pdf_page_index: 13, printed_page: 14, excerpt: rulesText, excerpt_start: 0, excerpt_end: rulesText.length, excerpt_complete: true };
  const query = vi.spyOn(liveApi, "queryRulesEvidence").mockResolvedValue({ schema: "dmb_rules_lookup_packet_v1", corpus: hit.corpus, ruleset_id: hit.ruleset_id, query_id: "f".repeat(64), normalized_query: "prone", status: "evidence", coverage: "One section only.", coverage_status: "limited", hits: [hit], additional_matches: false });
  const inspect = vi.spyOn(liveApi, "getRulesPassage").mockResolvedValue({ ...hit, schema: "dmb_rules_passage_v1", text: rulesText, attribution: "Public source attribution" });
  const save = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite");
  function NativeComposition() {
    const selected = useSelectedWorld();
    return selected.kind === "managed" ? <AgentInteractionProvider><AskPluginSlotProvider><PeekRegionProvider>
      <PlanSurfacePage /><LegacyProjectionHostAdapter /><PeekRegionSlot />
    </PeekRegionProvider></AskPluginSlotProvider></AgentInteractionProvider> : null;
  }
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><NativeComposition /></SelectedWorldProvider>);
  const writer = await screen.findByTestId("world-owned-plan-markdown-editor");
  const editor = (writer.querySelector(".ProseMirror") as any).editor;
  const original = editor.getJSON();
  act(() => { editor.commands.setTextSelection(2); editor.commands.insertContent("unsaved native Rules draft "); });
  const before = editor.getJSON(), selection = editor.state.selection.toJSON();
  expect(catalog).not.toHaveBeenCalled();
  const controls = within(screen.getByRole("group", { name: "Adventure controls" }));
  expect(controls.queryByRole("button", { name: "Statblocks", exact: true })).not.toBeInTheDocument();
  expect(controls.queryByRole("button", { name: "Rules Lawyer", exact: true })).not.toBeInTheDocument();
  const toolbox = controls.getByRole("button", { name: "Toolbox", exact: true });
  expect(toolbox).toHaveAttribute("data-guided-control", "image");
  fireEvent.click(toolbox);
  expect(await screen.findByRole("heading", { name: "Adventure Toolbox" })).toBeInTheDocument();
  expect(document.querySelectorAll('[data-guided-control~="image"]')).toHaveLength(1);
  expect(document.querySelector('[data-guided-control~="image"]')).toBe(toolbox);
  const tools = within(screen.getByRole("navigation", { name: "Toolbox tools" }));
  for (const name of ["Rules Lawyer", "Statblocks", "Scene encounter", "Sources", "Image Library"]) {
    expect(tools.getByRole("button", { name, exact: true })).toBeEnabled();
  }
  await screen.findByRole("region", { name: "Rules lookup", exact: true });
  await screen.findByRole("combobox", { name: "Rules source" });
  expect(catalog).toHaveBeenCalledTimes(1);
  fireEvent.change(screen.getByRole("textbox", { name: "Rules question" }), { target: { value: "prone" } });
  fireEvent.click(screen.getByRole("button", { name: "Look up rules" }));
  fireEvent.click(await screen.findByRole("button", { name: "Inspect cited passage" }));
  expect(await screen.findByRole("region", { name: "Cited rules passage" })).toHaveTextContent(rulesText);
  expect(query).toHaveBeenCalledTimes(1); expect(inspect).toHaveBeenCalledTimes(1);
  const statblocks = tools.getByRole("button", { name: "Statblocks", exact: true });
  statblocks.focus();
  fireEvent.click(statblocks);
  expect(statblocks).toHaveFocus();
  expect(await screen.findByTestId("create-and-generate-submit")).toBeInTheDocument();
  expect(screen.getByTestId("world-owned-plan-markdown-editor")).toBe(writer);
  expect(editor.getJSON()).toEqual(before); expect(editor.state.selection.toJSON()).toEqual(selection);
  fireEvent.click(screen.getByRole("button", { name: "Close toolbox", exact: true }));
  expect(editor.getJSON()).toEqual(before); expect(save).not.toHaveBeenCalled();
  act(() => editor.commands.undo()); expect(editor.getJSON()).toEqual(original);
});


it("root Plan exposes World selection instead of the campaign inventory and preserves recovery bytes", async () => {
  window.history.replaceState({}, "", "/plan?documentId=b7e0d9da-37ad-444a-9a62-25f7c61bb32d");
  const recoveryKey = "dmb:world-plan-local-draft:v2:elderwyld";
  const oldDraft = JSON.stringify({schema_version:"dmb_plan_promotion_recovery_v2",scope_mode:"world",
    world_id:"elderwyld",document_id:null,title:"Unsaved session",markdown:"# Recollections\nStill drafting.",revision:null});
  localStorage.setItem(recoveryKey, oldDraft);
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({records:[{
    world_id: "elderwyld", name: "Elderwyld",
  }]} as never);
  const legacyRead = vi.spyOn(liveApi, "getPlanView");
  render(<PlanSurfacePage />);
  expect(await screen.findByRole("link", {name: /Elderwyld/})).toHaveAttribute("href", "/adventure?world=elderwyld");
  expect(screen.queryByRole("button", { name: "Load Adventure" })).toBeNull();
  expect(legacyRead).not.toHaveBeenCalled();
  expect(readSelectedPlanDraft(recoveryKey)).toBe(oldDraft);
});


it("restores the selected Plan card after remount without a content write", async () => {
  mockSavedPlanForAgent(savedAgentPlanId,7,7,currentTwoScenePlanMarkdown);
  const prepare = vi.spyOn(liveApi,"prepareTiptapMarkdownWrite");
  const commit = vi.spyOn(liveApi,"commitWorldOwnedPlanMarkdownWrite");
  const scroll = vi.fn();
  const priorScroll = HTMLElement.prototype.scrollIntoView;
  HTMLElement.prototype.scrollIntoView = scroll;
  try {
    const tree = <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><VerifiedPlanPage /></SelectedWorldProvider>;
    let page = render(tree);
    await screen.findByTestId("world-owned-plan-markdown-editor");
    await screen.findByRole("button",{name:"Show card: Warehouse"});
    expect(screen.queryByRole("button", {name:"Cards",exact:true})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Show card: Warehouse"}));
    expect(screen.getByRole("button",{name:"Show card: Warehouse"})).toHaveAttribute("aria-current","true");
    page.unmount();
    const url = `/plan?world=${worldId}&documentId=${savedAgentPlanId}`;
    window.history.replaceState({},"",url);
    scroll.mockClear();
    page = render(<SelectedWorldProvider locationSnapshot={url}><VerifiedPlanPage /></SelectedWorldProvider>);
    await screen.findByTestId("world-owned-plan-markdown-editor");
    await screen.findByRole("button",{name:"Show card: Warehouse"});
    await waitFor(()=>expect(screen.getByRole("button",{name:"Show card: Warehouse"})).toHaveAttribute("aria-current","true"));
    expect(screen.getByRole("button",{name:"Next card",exact:true})).toBeDisabled();
    expect(screen.getByRole("button",{name:"Previous card",exact:true})).toBeEnabled();
    expect(prepare).not.toHaveBeenCalled();
    expect(commit).not.toHaveBeenCalled();
    page.unmount();
  } finally { HTMLElement.prototype.scrollIntoView = priorScroll; }
});

it("does not restore a scene absent from the current Plan draft", async () => {
  const {writePlanScenePosition} = await import("./planScenePosition");
  writePlanScenePosition(worldId,savedAgentPlanId,"scene:removed");
  mockSavedPlanForAgent(savedAgentPlanId,7,7,currentTwoScenePlanMarkdown);
  const prepare = vi.spyOn(liveApi,"prepareTiptapMarkdownWrite");
  window.history.replaceState({},"",`/plan?world=${worldId}&documentId=${savedAgentPlanId}&view=cards`);
  render(<SelectedWorldProvider locationSnapshot={window.location.pathname+window.location.search}><AgentEnabledPlanPage /></SelectedWorldProvider>);
  await screen.findByTestId("world-owned-plan-markdown-editor");
  const arrival = await screen.findByRole("button",{name:"Show card: Arrival"});
  await waitFor(()=>expect(arrival).toHaveAttribute("aria-current","true"));
  await openPlanConversation();
  expect(within(savedWorldPlanConversation()).getByRole("group", { name: "Question focus" })).toHaveTextContent("Arrival");
  expect(screen.getByRole("button",{name:"Previous card",exact:true})).toBeDisabled();
  expect(prepare).not.toHaveBeenCalled();
});

it("resumes only the most recent Run for the selected Adventure from Play", async () => {
  const runId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
  vi.mocked(liveApi.getAdventureResumeId).mockResolvedValue(runId);
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const url = `/adventure?world=${worldId}&documentId=${savedAgentPlanId}`;
  window.history.replaceState({}, "", url);
  render(<SelectedWorldProvider locationSnapshot={url}><VerifiedPlanPage /></SelectedWorldProvider>);
  expect(screen.queryByRole("button", { name: "Saved sessions" })).not.toBeInTheDocument();
  const play = await screen.findByRole("button", { name: "Start Play" });
  await waitFor(() => expect(play).toBeEnabled());
  fireEvent.click(play);
  await waitFor(() => expect(new URLSearchParams(window.location.search).get("run")).toBe(runId));
  expect(new URLSearchParams(window.location.search).get("mode")).toBe("run");
  expect(screen.queryByRole("dialog", { name: "Start Play" })).not.toBeInTheDocument();
  expect(liveApi.getAdventureResumeId).toHaveBeenCalledExactlyOnceWith(worldId, savedAgentPlanId);
});

it("opens the scene handed off from Run ahead of the previous Prep card", async () => {
  const { writePlanScenePosition } = await import("./planScenePosition");
  writePlanScenePosition(worldId, savedAgentPlanId, "scene:arrival");
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
  const url = `/adventure?world=${worldId}&documentId=${savedAgentPlanId}&card=scene%3Awarehouse&view=cards`;
  window.history.replaceState({}, "", url);
  const page = render(<SelectedWorldProvider locationSnapshot={url}><VerifiedPlanPage /></SelectedWorldProvider>);
  const warehouse = await screen.findByRole("button", { name: "Show card: Warehouse" });
  await waitFor(() => expect(warehouse).toHaveAttribute("aria-current", "true"));
  fireEvent.click(screen.getByRole("button", { name: "Show card: Arrival" }));
  expect(new URLSearchParams(window.location.search).has("card")).toBe(false);
  page.unmount();
  render(<SelectedWorldProvider locationSnapshot={window.location.pathname + window.location.search}><VerifiedPlanPage /></SelectedWorldProvider>);
  const arrival = await screen.findByRole("button", { name: "Show card: Arrival" });
  await waitFor(() => expect(arrival).toHaveAttribute("aria-current", "true"));
  expect(prepare).not.toHaveBeenCalled();
});

it('opens the current scene encounter tool while retaining the mounted Plan editor and scene position',async()=>{
  mockSavedPlanForAgent(savedAgentPlanId,7,7,currentTwoScenePlanMarkdown);
  const sceneApi=await import('../combat/sceneTemplatesApi');vi.spyOn(sceneApi,'getSceneTemplate').mockResolvedValue(null);
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentInteractionProvider><AskPluginSlotProvider><PlanSurfacePage/><LegacyProjectionHostAdapter/></AskPluginSlotProvider></AgentInteractionProvider></SelectedWorldProvider>);
  const editor=await screen.findByTestId('world-owned-plan-editor');const before=editor.querySelector('.ProseMirror');
  await openPlanToolboxTab('Scene encounter');
  await screen.findByRole('region',{name:'Encounter preparation for Arrival'});
  expect(before?.isConnected).toBe(true);expect(editor.querySelector('.ProseMirror')).toBe(before);
  expect(sceneApi.getSceneTemplate).toHaveBeenCalledWith(expect.objectContaining({worldId,documentId:savedAgentPlanId,sceneId:'scene:arrival'}));
});

it('opens a citation from the editable Plan card without writing to the Plan', async () => {
  const {savedCitationPreviewFixture} = await import('../test/savedCitationPreviewFixture');
  const {body, citation} = await savedCitationPreviewFixture();
  const turnId = '00000000-0000-4000-8000-000000000001';
  const markdown = currentTwoScenePlanMarkdown.replace('The keeper waits beneath the black arch.',
    `The keeper waits beneath the black arch. [Supporting cue](#dmb-ref:citation:excerpt_${turnId}_0)`);
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, markdown);
  const read = vi.spyOn(liveApi, 'getAgentNativeBodyExcerpt').mockResolvedValue({
    schema:'dmb_agent_native_body_excerpt_read_v2', world_id:worldId, turn_id:turnId, citation_index:0,
    citation, content:body, display_label:'Bridge recap',
  });
  const save = vi.spyOn(liveApi, 'prepareTiptapMarkdownWrite');
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  const editor = within(await screen.findByRole('region', {name:'Focused card'}));
  const chip = await editor.findByRole('button', {name:'Supporting cue'});
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(chip);
  expect(await screen.findByText(body)).toBeInTheDocument();
  expect(read).toHaveBeenCalledExactlyOnceWith(worldId, turnId, 0);
  const close = screen.getByRole('button', {name:'Close passage'});
  expect(close).toHaveFocus();
  fireEvent.click(close);
  expect(chip).toHaveFocus();
  expect(screen.queryByText(body)).not.toBeInTheDocument();
  const response = await read.mock.results[0]!.value;
  let finish!: (value: Awaited<typeof response>) => void;
  read.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  fireEvent.click(chip);
  await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
  fireEvent.click(screen.getByRole('button', {name:'Show card: Warehouse'}));
  await act(async () => { finish(response); });
  expect(screen.queryByRole('region', {name:'Opened source passage'})).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', {name:'Show card: Arrival'}));
  expect(screen.queryByRole('region', {name:'Opened source passage'})).not.toBeInTheDocument();
  expect(save).not.toHaveBeenCalled();
});

it('attaches a saved Build section through the selected Plan scene and reopens its citation', async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const id = '00000000-0000-4000-8000-000000000087';
  const markdown = '## Consequences\nThe locked gate opens at dawn.';
  const digest = createHash('sha256').update(markdown).digest('hex');
  const record = { document_id: id, world_id: worldId, title: 'Publisher source',
    kind: 'worldbuilding_source', status: 'active', content_status: 'committed' } as const;
  const snapshot = { record, committed_markdown: markdown, committed_content_sha256: digest } as
    Awaited<ReturnType<typeof liveApi.getSavedPagePassage>>;
  vi.spyOn(liveApi, 'listWorkspacePageInventory').mockResolvedValue({
    schema_version: 'dmb_workspace_document_registry_v1', records: [snapshot.record], campaign_tags: [],
    next_before_updated_at: null, next_before_document_id: null,
  });
  const read = vi.spyOn(liveApi, 'getSavedPagePassage').mockResolvedValue(snapshot);
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  fireEvent.click(await screen.findByRole('button', {name: 'Show card: Warehouse'}));
  await openPlanToolboxTab('Sources');
  const prep = within(await screen.findByRole('region', {name: 'Sources for Warehouse'}));
  fireEvent.click(prep.getByRole('button', {name: 'Load World sources'}));
  fireEvent.change(await prep.findByLabelText('Source document'), {target: {value: id}});
  const add = await prep.findByRole('button', {name: 'Add passage to Warehouse'});
  fireEvent.click(add);
  await prep.findByText('Passage added to the scene.');
  fireEvent.click(screen.getByRole('button', {name: 'Close toolbox'}));
  const markdownEditor = screen.getByTestId('world-owned-plan-editor').querySelector('.ProseMirror') as HTMLElement & {editor: Editor};
  expect(markdownEditor.editor.getJSON().content).toEqual(expect.arrayContaining([
    expect.objectContaining({content: [expect.objectContaining({type: 'runbookReference', attrs: expect.objectContaining({refId: `section_${id}_${digest}_0`})})]}),
  ]));
  fireEvent.click(await screen.findByRole('button', {name: 'Publisher source · Consequences'}));
  const passage = await screen.findByRole('region', {name: 'Opened source passage'});
  await waitFor(() => expect(passage).toHaveTextContent('The locked gate opens at dawn.'));
  expect(read).toHaveBeenCalledTimes(3);
});

it.each(["", "&card=scene%3Aarrival"])('inserts a named card before the selected outline card (%s)', async cardHint => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const url = `/adventure?world=${worldId}&documentId=${savedAgentPlanId}${cardHint}`;
  window.history.replaceState({}, "", url);
  render(<SelectedWorldProvider locationSnapshot={url}><VerifiedPlanPage /></SelectedWorldProvider>);
  const outlineButton = await screen.findByRole('button', { name: 'Edit cards and choices', exact: true });
  fireEvent.click(outlineButton);
  const outline = within(screen.getByRole('list', { name: 'Plan cards' }));
  fireEvent.click(outline.getByText('Insert a card before Warehouse', { exact: true }));
  const insert = within(outline.getByText('Insert a card before Warehouse', { exact: true }).closest('details')!);
  fireEvent.change(insert.getByLabelText('New card title'), { target: { value: 'Across the bridge' } });
  fireEvent.click(insert.getByRole('button', { name: 'Insert card' }));
  expect(await screen.findByRole('region', { name: 'Prepare Across the bridge' })).toBeVisible();
  expect(new URLSearchParams(window.location.search).has("card")).toBe(false);
  fireEvent.click(outlineButton);
  const entries = within(await screen.findByRole('list', { name: 'Plan cards' })).getAllByRole('listitem');
  expect(entries.findIndex(entry => entry.textContent?.startsWith('Across the bridge')))
    .toBeLessThan(entries.findIndex(entry => entry.textContent?.startsWith('Warehouse')));
  expect(within(screen.getByRole('list', { name: 'Plan cards' })).getByRole('button', { name: 'Across the bridge', exact: true })).toBeVisible();
});

it('opens a saved scene card from the Plan outline', async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  fireEvent.click(await screen.findByRole('button', { name: 'Edit cards and choices', exact: true }));
  const outline = screen.getByRole('list', { name: 'Plan cards' });
  fireEvent.click(within(outline).getByRole('button', { name: 'Warehouse' }));
  expect(screen.queryByRole('list', { name: 'Plan cards' })).not.toBeInTheDocument();
  expect(await screen.findByRole('region', { name: 'Focused card' })).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Edit cards and choices', exact: true }));
  fireEvent.click(within(screen.getByRole('list', { name: 'Plan cards' }))
    .getByRole('button', { name: 'Add a choice to Warehouse' }));
  const prep = within(await screen.findByRole('region', { name: 'Prepare Warehouse' }));
  expect(await prep.findByLabelText('Choice title')).toBeVisible();
});

it('connects a named choice from the selected card without using the editor cursor', async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  render(<SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><VerifiedPlanPage /></SelectedWorldProvider>);
  fireEvent.click(await screen.findByRole('button', {name: 'Show card: Warehouse'}));
  const scene = within(await screen.findByRole('region', {name: 'Focused card'}));
  const prep = within(scene.getByRole('region', {name: 'Prepare Warehouse'}));
  expect(within(screen.getByRole('group', {name: 'Adventure controls'})).queryByRole('button', {name: 'Add a choice'})).not.toBeInTheDocument();
  fireEvent.click(prep.getByRole('button', {name: 'Add a choice'}));
  fireEvent.click(prep.getByRole('button', {name: 'Cancel'}));
  expect(prep.getByRole('button', {name: 'Add a choice'})).toHaveFocus();
  fireEvent.click(prep.getByRole('button', {name: 'Add a choice'}));
  fireEvent.change(prep.getByLabelText('Choice title'), {target: {value: 'What now?'}});
  fireEvent.change(prep.getByLabelText('Outcome 1'), {target: {value: 'Go back'}});
  fireEvent.change(prep.getByLabelText('Outcome 2'), {target: {value: 'Go back'}});
  fireEvent.change(prep.getByLabelText('Destination 1'), {target: {value: 'scene:arrival'}});
  fireEvent.change(prep.getByLabelText('Destination 2'), {target: {value: 'scene:arrival'}});
  fireEvent.click(prep.getByRole('button', {name: 'Add connected choice'}));
  expect(prep.getByRole('alert')).toHaveTextContent('different labels');
  fireEvent.change(prep.getByLabelText('Outcome 2'), {target: {value: 'Retreat quietly'}});
  fireEvent.change(prep.getByLabelText('Destination 2'), {target: {value: 'new'}});
  fireEvent.change(prep.getByLabelText('New card title for outcome 2'), {target: {value: 'The quiet lane'}});
  fireEvent.change(prep.getByLabelText('Rejoin after outcome 2'), {target: {value: 'scene:arrival'}});
  fireEvent.click(prep.getByRole('button', {name: 'Add connected choice'}));
  expect(prep.queryByRole('form')).not.toBeInTheDocument();
  expect(prep.getByRole('button', {name: 'Add a choice'})).toHaveFocus();
  const cardEditor = () => (screen.getByTestId("world-owned-plan-markdown-editor").querySelector(".ProseMirror") as HTMLElement & { editor: Editor }).editor;
  const withChoice = cardEditor().getJSON();
  act(() => { cardEditor().commands.undo(); });
  expect(JSON.stringify(cardEditor().getJSON())).not.toContain("The quiet lane");
  act(() => { cardEditor().commands.redo(); });
  expect(cardEditor().getJSON()).toEqual(withChoice);
  fireEvent.click(screen.getByRole('button', {name: 'Flow outline'}));
  const flow = within(screen.getByRole('dialog', {name: 'Adventure flow'}));
  expect(flow.getByText('Go back', {exact: false})).toBeInTheDocument();
  expect(flow.getByText('Retreat quietly', {exact: false})).toBeInTheDocument();
  expect(flow.getByText(/opens The quiet lane/)).toBeInTheDocument();
});


it.each(["saved", "applying", "different-revision"] as const)(
  "recovers only a verified saved Plan application when the receipt is %s",
  async variant => {
    const reviewApi = await import("../api/planAuthoringReviewApi");
    const markdown = "# Arrival\n\n> [!RULES]\n> Travel pace is set by the GM.\n";
    const record = mockSavedPlanForAgent(savedAgentPlanId, 8, 8, markdown);
    const committed = await liveApi.getWorldOwnedPlanCommittedRevision(record.document_id);
    const getCommitted = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue({
      ...committed, has_divergent_working_copy: false,
    });
    getCommitted.mockClear();
    const hold = {
      world_id: worldId,
      document_id: record.document_id,
      action_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
      application_id: "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
    };
    const key = `dmb:plan-application-hold:v1:${encodeURIComponent(worldId)}:${encodeURIComponent(record.document_id)}:${hold.action_id}:${hold.application_id}`;
    localStorage.setItem(key, JSON.stringify(hold));
    const application = {
      application_id: hold.application_id,
      capture: { world_id: worldId, document_id: record.document_id },
      outcome: variant === "applying" ? "applying" : "saved",
      after_markdown: markdown,
      after_draft_sha256: committed.content_sha256,
      after_title: record.title,
      saved_revision_n: variant === "different-revision" ? committed.revision_n - 1 : committed.revision_n,
      saved_work_revision_id: committed.work_revision_id,
    } as import("../api/planAuthoringReviewApi").PlanReviewApplication;
    const read = vi.spyOn(reviewApi, "readPlanAuthoringReview").mockResolvedValue({
      schema: "dmb_plan_authoring_review_snapshot_v1",
      world_id: worldId,
      action_id: hold.action_id,
      origin_sha256: "a".repeat(64),
      review: { applications: [application] } as import("../api/planAuthoringReviewApi").PlanAuthoringReview,
    });
    const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite");
    const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite");
    const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
    render(<SelectedWorldProvider locationSnapshot={location}><VerifiedPlanPage /></SelectedWorldProvider>);
    const editor = await screen.findByTestId("world-owned-plan-markdown-editor");
    await waitFor(() => expect(read).toHaveBeenCalledWith(worldId, hold.action_id));
    if (variant === "saved") {
      await waitFor(() => expect(localStorage.getItem(key)).toBeNull());
      expect(screen.getByText("Suggestion saved to this Plan.")).toBeInTheDocument();
    } else {
      if (variant === "different-revision") {
        await waitFor(() => expect(getCommitted).toHaveBeenCalledWith(record.document_id));
      }
      expect(localStorage.getItem(key)).toBe(JSON.stringify(hold));
    }
    expect(screen.queryByRole("button", { name: "Use saved Plan version" })).not.toBeInTheDocument();
    expect(editor).toHaveTextContent("Travel pace is set by the GM.");
    expect(prepare).not.toHaveBeenCalled();
    expect(commit).not.toHaveBeenCalled();
  },
);

it('fences ordinary Plan Save during proposal apply, uncertain confirmation and reload',async()=>{
  mockSavedPlanForAgent(savedAgentPlanId,7,7,'# Plan\n\nOpening frame');
  const prepareSave=vi.spyOn(liveApi,'prepareTiptapMarkdownWrite');
  const commitSave=vi.spyOn(liveApi,'commitWorldOwnedPlanMarkdownWrite');
  const tree=()=> <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>;
  let mounted=render(tree());
  await screen.findByTestId('world-owned-plan-markdown-editor');
  await waitFor(()=>expect(planImageHostCapture.props?.editBridge?.captureAuthoring).toBeTypeOf('function'));
  const bridge=planImageHostCapture.props.editBridge;
  const identity={idempotencyKey:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',conversationId:'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',pointerRevision:1};
  let captured:any,prepared:any;
  const expected={worldId,documentId:savedAgentPlanId,threadId:'synthetic-thread',namespace:'synthetic-plan'};
  const binding=()=>({mounted:true,verifiedWorldId:worldId,activeThreadId:'synthetic-thread',
    scope:{campaignId:'synthetic-plan',surfaceId:'plan',sessionNumber:null,documentId:savedAgentPlanId}});
  await act(async()=>{captured=await bridge.captureAuthoring(identity);
    prepared=await bridge.prepareAuthoring(captured.target,'A proposed opening.','cccccccc-cccc-4ccc-8ccc-cccccccccccc',expected,binding);});
  const application={application_id:'dddddddd-dddd-4ddd-8ddd-dddddddddddd',capture:captured.capture,
    markdown:prepared.admitted.canonicalMarkdown,after_editor_json:prepared.afterEditorJson,after_editor_sha256:prepared.afterEditorSha256,
    after_markdown:prepared.afterMarkdown,after_draft_sha256:prepared.afterDraftSha256,after_title:bridge.authoringTitle(),outcome:'applying'};
  let rejectConfirm!:(reason:Error)=>void;
  const confirm=vi.fn(()=>new Promise((_resolve,reject)=>{rejectConfirm=reject;}));
  const ordinarySave=capturedPlanControls().save;
  let saving!:Promise<unknown>,competing!:Promise<unknown>;
  act(()=>{saving=bridge.saveAuthoring(captured.target,prepared,application,expected,binding,confirm);
    void saving.catch(()=>undefined);
    competing=bridge.saveAuthoring(captured.target,prepared,{...application,application_id:'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'},expected,binding,confirm);
    void competing.catch(()=>undefined);});
  await act(async()=>{await expect(competing).rejects.toThrow(/pending application/);});
  act(()=>ordinarySave());
  await waitFor(()=>expect(confirm).toHaveBeenCalledTimes(1));
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,800));});
  expect(prepareSave).not.toHaveBeenCalled();expect(commitSave).not.toHaveBeenCalled();
  const key=`dmb:world-plan-local-draft:v2:${worldId}`;
  const holdKey=Object.keys(localStorage).find(key=>key.startsWith('dmb:plan-application-hold:v1:'))!;
  expect(JSON.parse(localStorage.getItem(holdKey)!).application_id).toBe(application.application_id);
  await act(async()=>{rejectConfirm(new Error('Lost confirmation response'));await saving.catch(()=>undefined);});
  const retained=JSON.parse(readSelectedPlanDraft(key)!);expect(retained.markdown).toContain('A proposed opening.');
  mounted.unmount();mounted=render(tree());
  await screen.findByTestId('world-owned-plan-markdown-editor');
  act(()=>capturedPlanControls().save());
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,800));});
  expect(prepareSave).not.toHaveBeenCalled();expect(commitSave).not.toHaveBeenCalled();
  expect(JSON.parse(localStorage.getItem(holdKey)!).application_id).toBe(application.application_id);
  expect(screen.getByTestId('world-owned-plan-markdown-editor')).toHaveTextContent('A proposed opening.');
  mounted.unmount();
  // Opening another Plan rewrites the ordinary current-draft slot; the pending
  // application pointer must survive independently through another reload.
  const other='other-plan-navigation';
  mockSavedPlanForAgent(other,7,7,'# Other Plan\n');
  const otherTree=()=> <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${other}`}><AgentEnabledPlanPage /></SelectedWorldProvider>;
  mounted=render(otherTree());await screen.findByTestId('world-owned-plan-markdown-editor');mounted.unmount();
  mounted=render(otherTree());await screen.findByTestId('world-owned-plan-markdown-editor');mounted.unmount();
  mockSavedPlanForAgent(savedAgentPlanId,7,7,'# Plan\n\nOpening frame');
  mounted=render(tree());await screen.findByTestId('world-owned-plan-markdown-editor');
  act(()=>capturedPlanControls().save());
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,800));});
  expect(prepareSave).not.toHaveBeenCalled();expect(commitSave).not.toHaveBeenCalled();
  expect(JSON.parse(localStorage.getItem(holdKey)!).application_id).toBe(application.application_id);
  const recoveryApi=await import('../api/planAuthoringReviewApi');
  const actionId=prepared.admitted.response.action_id;
  const savedReview={schema:'dmb_plan_authoring_review_snapshot_v1',world_id:worldId,action_id:actionId,origin_sha256:'a'.repeat(64),
    review:{applications:[application]}};
  const readReview=vi.spyOn(recoveryApi,'readPlanAuthoringReview').mockResolvedValue(savedReview as any);
  const currentBridge=planImageHostCapture.props.editBridge;
  await expect(currentBridge.reconcileAuthoring(actionId,application.application_id)).rejects.toThrow(/still unresolved/);
  expect(localStorage.getItem(holdKey)).not.toBeNull();
  readReview.mockResolvedValue({...savedReview,review:{applications:[{...application,outcome:'superseded'}]}} as any);
  const editorNode=screen.getByTestId('world-owned-plan-markdown-editor');const beforeRecovery=editorNode.textContent;
  await act(async()=>{await currentBridge.reconcileAuthoring(actionId,application.application_id);});
  expect(localStorage.getItem(holdKey)).toBeNull();expect(editorNode.textContent).toBe(beforeRecovery);
  mounted.unmount();
  mounted=render(tree());
  expect(await screen.findByTestId('world-owned-plan-markdown-editor')).toHaveTextContent('A proposed opening.');
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,850));});
  expect(prepareSave).not.toHaveBeenCalled();
  mounted.unmount();
});


it('serializes two mounted Plan hosts so only one pending application can mutate the page',async()=>{
  mockSavedPlanForAgent(savedAgentPlanId,7,7,'# Plan\n\nOpening frame');
  const ordinary=vi.spyOn(liveApi,'prepareTiptapMarkdownWrite');
  const tree=()=> <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><AgentEnabledPlanPage /></SelectedWorldProvider>;
  const first=render(tree());await within(first.container).findByTestId('world-owned-plan-markdown-editor');
  await waitFor(()=>expect(planImageHostCapture.props?.editBridge?.captureAuthoring).toBeTypeOf('function'));
  const a=planImageHostCapture.props.editBridge;
  const second=render(tree());await within(second.container).findByTestId('world-owned-plan-markdown-editor');
  await waitFor(()=>{expect(planImageHostCapture.props?.editBridge?.captureAuthoring).toBeTypeOf('function');expect(planImageHostCapture.props.editBridge).not.toBe(a);});
  const b=planImageHostCapture.props.editBridge;
  const expected={worldId,documentId:savedAgentPlanId,threadId:'synthetic-thread',namespace:'synthetic-plan'};
  const binding=()=>({mounted:true,verifiedWorldId:worldId,activeThreadId:'synthetic-thread',
    scope:{campaignId:'synthetic-plan',surfaceId:'plan',sessionNumber:null,documentId:savedAgentPlanId}});
  async function prepared(bridge:any,action:string,applicationId:string){
    const captured=await bridge.captureAuthoring({idempotencyKey:action,conversationId:'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',pointerRevision:1});
    const draft=await bridge.prepareAuthoring(captured.target,'Only one proposed opening.',action,expected,binding);
    return {captured,draft,application:{application_id:applicationId,capture:captured.capture,
      markdown:draft.admitted.canonicalMarkdown,after_editor_json:draft.afterEditorJson,after_editor_sha256:draft.afterEditorSha256,
      after_markdown:draft.afterMarkdown,after_draft_sha256:draft.afterDraftSha256,after_title:bridge.authoringTitle(),outcome:'applying'}};
  }
  let left:any,right:any;
  await act(async()=>{left=await prepared(a,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','cccccccc-cccc-4ccc-8ccc-cccccccccccc');
    right=await prepared(b,'dddddddd-dddd-4ddd-8ddd-dddddddddddd','eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee');});
  const confirm=vi.fn(async()=>{throw new Error('Unknown confirmation outcome');});
  let results:PromiseSettledResult<unknown>[]=[];
  await act(async()=>{results=await Promise.allSettled([
    a.saveAuthoring(left.captured.target,left.draft,left.application,expected,binding,confirm),
    b.saveAuthoring(right.captured.target,right.draft,right.application,expected,binding,confirm),
  ]);});
  expect(confirm).toHaveBeenCalledTimes(1);expect(results.every(item=>item.status==='rejected')).toBe(true);
  expect(within(first.container).getByTestId('world-owned-plan-markdown-editor')).toHaveTextContent('Only one proposed opening.');
  expect(within(second.container).getByTestId('world-owned-plan-markdown-editor')).not.toHaveTextContent('Only one proposed opening.');
  expect(Object.keys(localStorage).filter(key=>key.startsWith('dmb:plan-application-hold:v1:'))).toHaveLength(1);
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,800));});expect(ordinary).not.toHaveBeenCalled();
  first.unmount();second.unmount();
});

it.each(['valid','revision_failed','history_failed','foreign_history','concurrent_reply','offered_boundary','altered_boundary','wrong_work_revision','lost_confirm','lost_confirm_newer','lost_before_commit','newer_draft','move','composed','composed_lost_ack'] as const)('ordinary first Send stages an editable Plan object, saves once and reloads it without drafting in chat (%s)',async mode=>{
  const composed = mode === 'composed' || mode === 'composed_lost_ack';
  const source = composed ? 'Original préparation.\n\nOriginal préparation.\n\n## Retained heading\n'
    : '# Plan\n\nOriginal preparation.\n';
  const record=mockSavedPlanForAgent(savedAgentPlanId,7,7,source);
  if (composed) {
    const block = (text: string, id: string) => ({type:'paragraph',attrs:{pageBlockId:id},content:[{type:'text',text}]});
    const doc = {type:'doc',content:[{type:'pageRow',attrs:{id:'row',min_height:160,line_mode:'border'},content:[
      {type:'pageSlot',attrs:{id:'left',width:7},content:[block('Original préparation.','left-block')]},
      {type:'pageSlot',attrs:{id:'right',width:5},content:[block('Original préparation.','right-block')]},
    ]},{type:'heading',attrs:{pageBlockId:'retained-heading',level:2},content:[{type:'text',text:'Retained heading'}]}]};
    const layout = projectPresentation(doc, source, doc).presentation!;
    const digest = createHash('sha256').update(source).digest('hex');
    const snapshot = await liveApi.getWorldOwnedPlanSnapshot(savedAgentPlanId);
    const revision = await liveApi.getWorldOwnedPlanCommittedRevision(savedAgentPlanId);
    vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({...snapshot,content_sha256:digest,
      page_presentation:layout,page_presentation_sha256:presentationFingerprint(layout)});
    vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue({...revision,content_sha256:digest});
  }
  const reviewApi=await import('../api/planAuthoringReviewApi');
  const conversationId='11111111-1111-4111-8111-111111111111';let conversationReady=false;
  serverHistorySnapshot = () => ({schema:'dmb_agent_conversation_history_v3',world_id:worldId,
    conversation_state:conversationReady?'active':'absent',conversation_id:conversationReady?conversationId:null,
    active_conversation_id:conversationReady?conversationId:null,pointer_revision:conversationReady?1:0,turns:[...serverHistoryTurns],next_before_sequence:null});
  const newConversation=vi.spyOn(liveApi,'postWorldAgentNewConversation').mockImplementation(async(owner,request)=>{
    expect(request.expected_active_conversation_id).toBeNull();expect(request.expected_pointer_revision).toBe(0);
    const retained=Object.keys(localStorage).map(key=>localStorage.getItem(key)).some(raw=>raw?.includes(request.command_id));
    expect(retained).toBe(true);conversationReady=true;
    return {schema:'dmb_agent_new_conversation_response_v1',world_id:owner,conversation_id:conversationId,active_conversation_id:conversationId,pointer_revision:1};
  });
  const hash=(text:string)=>createHash('sha256').update(text).digest('hex');
  const action='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',turn='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
  let proposal:any,review:any=null,originHash='',lostConfirm=false;
  const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockImplementation(async request=>{
    expect(conversationReady).toBe(true);expect(request.plan_authoring_capture).toBeDefined();
    if (composed) {
      expect(request.plan_placement_catalog).toBeUndefined();
      expect(request.plan_authoring_capture).toMatchObject({schema:'dmb_plan_authoring_composed_snapshot_v1',
        target_kind:'offer_slot_placement',selected_paragraph:null,selection_witness_text:''});
    } else {
      expect(request.plan_placement_catalog?.schema).toBe('dmb_plan_placement_catalog_v2');
      expect(request.plan_placement_catalog?.entries.some(entry=>entry.kind==='after_paragraph')).toBe(true);
    }
    const response:any=worldPlanAgentResponse(request);
    let capture: any = request.plan_authoring_capture!;
    if (composed) {
      const {selected_paragraph: _selection, ...opening} = capture;
      capture = {...opening, schema:'dmb_plan_authoring_slot_boundary_capture_v1',target_kind:'insert_at_slot_boundary',
        slot_address:{row_index:0,row_id:'row',slot_index:1,slot_id:'right',child_index:0,block_id:'right-block',relation:'after'}};
    }
    if (mode === 'offered_boundary' || mode === 'altered_boundary') {
      const placement = request.plan_placement_catalog!.entries.find(entry => entry.kind === 'end_page')!;
      capture = {...capture, schema:'dmb_plan_authoring_boundary_capture_v1', target_kind:'insert_at_boundary',
        root_boundary:placement.root_boundary, from:placement.position, to:placement.position};
      if (mode === 'altered_boundary') capture.draft_generation += 1;
    }
    expect(capture.conversation_id).toBe(conversationId);expect(capture.expected_pointer_revision).toBe(1);
    expect(capture.idempotency_key).toBe(historyCorrelationKey(request));
    const markdown=composed?'A traveling keeper may ask about the lantern.\n'
      :'## Proposed visitors\n\nA traveling keeper may ask about the lantern.\n';
    const origin={schema:'dmb_plan_jev_proposal_origin_v1',action_id:action,idempotency_key:capture.idempotency_key,
      action_request_fingerprint:'c'.repeat(64),action_fence:1,basis:structuredClone(response.plan_context.receipt.plan_basis),
      conversation_id:conversationId,turn_id:turn,product_attempt:1,expected_pointer_revision:1,
      context_receipt_sha256:response.plan_context.receipt.context_receipt_sha256,execution_policy_sha256:'d'.repeat(64),
      capture_sha256:hash(canonicalFixtureJson(capture)),controller_attempt_id:'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
      selection_event_id:'dddddddd-dddd-4ddd-8ddd-dddddddddddd',expected_turn_revision:2,
      writer_attempt_id:'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',writer_envelope_sha256:'e'.repeat(64),raw_reply_sha256:'f'.repeat(64),
      evidence_event_ids:[],replacement_markdown_sha256:hash(markdown)};
    if(mode==='wrong_work_revision')origin.basis.work_revision_id='ffffffff-ffff-4fff-8fff-ffffffffffff';
    proposal={schema:'dmb_plan_authored_proposal_v1',capture,origin,replacement_markdown:markdown};originHash=hash(canonicalFixtureJson(origin));
    const retained=serverHistoryTurns.at(-1)!;retained.turn_id=turn;if(mode!=='altered_boundary')retained.plan_proposal=proposal;
    return {...response,plan_proposal:proposal};
  });
  vi.spyOn(reviewApi,'readPlanAuthoringReview').mockImplementation(async()=>({schema:'dmb_plan_authoring_review_snapshot_v1',
    world_id:worldId,action_id:action,origin_sha256:originHash,review}));
  const commands=vi.spyOn(reviewApi,'commandPlanAuthoringReview').mockImplementation(async(_world,_action,command)=>{
    if (mode==='composed_lost_ack' && command.command_id===review?.last_command_id) return review;
    expect(command.expected_revision).toBe(review?.revision??0);expect(command.origin_sha256).toBe(originHash);
    if(command.operation==='open')review={schema:'dmb_plan_authoring_review_v1',world_id:worldId,action_id:action,origin_sha256:originHash,
      revision:0,state:'editing',markdown:proposal.replacement_markdown,markdown_sha256:hash(proposal.replacement_markdown),capture:proposal.capture,applications:[]};
    if(command.operation==='move')review={...review,capture:command.capture};
    if(command.operation==='save')review={...review,markdown:command.markdown,markdown_sha256:hash(command.markdown)};
    if(command.operation==='prepare'||command.operation==='prepare_slot')review={...review,state:'applying',applications:[{...command,capture:review.capture,
      markdown:review.markdown,markdown_sha256:review.markdown_sha256,base_work_revision_id:proposal.origin.basis.work_revision_id,
      base_revision_n:4,outcome:'applying',saved_work_revision_id:null,saved_revision_n:null}]};
    if(command.operation==='confirm'&&mode==='lost_before_commit'&&!lostConfirm){lostConfirm=true;throw new Error('Lost confirmation before commit');}
    if(command.operation==='confirm'){
      const application=review.applications.at(-1),updated={...record,revision:8};
      const previous=await liveApi.getWorldOwnedPlanCommittedRevision(savedAgentPlanId);
      vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({schema_version:'dmb_workspace_document_snapshot_v2',record:updated,
        markdown:application.after_markdown,content_sha256:application.after_draft_sha256,file_fingerprint:'postgres',file_exists:true,loaded_revision:8,
        ...(composed?{page_presentation:application.after_page_presentation,
          page_presentation_sha256:application.after_page_presentation_sha256}:{})});
      vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue({...previous,object_revision:8,revision_n:5,
        work_revision_id:'00000000-0000-4000-8000-000000000005',markdown:application.after_markdown,content_sha256:application.after_draft_sha256});
      review={...review,state:'applied',applications:[{...application,outcome:'saved',saved_work_revision_id:'00000000-0000-4000-8000-000000000005',saved_revision_n:5}]};
    }
    review={...review,revision:review.revision+1,last_command_id:command.command_id,last_command_sha256:'a'.repeat(64),updated_at:'2026-10-26T00:00:00Z'};
    if(command.operation==='confirm'&&(mode==='lost_confirm'||mode==='lost_confirm_newer'||mode==='composed_lost_ack')&&!lostConfirm){lostConfirm=true;throw new Error('Lost confirmation after commit');}
    return review;
  });
  const ordinary=vi.spyOn(liveApi,'prepareTiptapMarkdownWrite');
  const tree=()=> <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}&documentId=${savedAgentPlanId}`}><WorldHostedPlanPage /></SelectedWorldProvider>;
  let mounted=render(tree());await screen.findByTestId('world-owned-plan-markdown-editor');await openPlanConversation();
  const editor=(screen.getByTestId('world-owned-plan-markdown-editor').querySelector('.ProseMirror') as any).editor;
  act(()=>editor.commands.setTextSelection(editor.state.doc.content.size-1));
  const conversation=savedWorldPlanConversation();
  fireEvent.change(messageDungeonBuddyField(conversation),{target:{value:composed
    ?'Insert a note about visitors after the preparation in the right column.'
    :'Invent a short section of possible visitors and put it on this Plan.'}});
  const send=within(conversation).getByRole('button',{name:'Send message',exact:true});
  await waitFor(()=>expect(send).toBeEnabled());
  const readRevision = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision);
  const history = vi.mocked(liveApi.getWorldAgentConversationHistory);
  const transcript = vi.mocked(conversationLibraryApi.readActiveConversationMessages).mockClear();
  if (mode === 'valid') {
    let releaseHistory!: () => void;
    const historyGate = new Promise<void>(resolve => { releaseHistory = resolve; });
    expect(readRevision).not.toHaveBeenCalled();
    history.mockClear();
    history.mockImplementationOnce(async owner => {
      await historyGate;
      return serverHistorySnapshot(owner);
    });
    fireEvent.click(send);
    try {
      await waitFor(() => expect(readRevision).toHaveBeenCalledTimes(1));
      expect(history).toHaveBeenCalledTimes(1);
      expect(transcript).not.toHaveBeenCalled();
      expect(post).not.toHaveBeenCalled();
    } finally {
      releaseHistory();
    }
  } else if (mode === 'revision_failed' || mode === 'history_failed' || mode === 'foreign_history' || mode === 'concurrent_reply') {
    const failure = new Error('First Send verification unavailable');
    if (mode === 'concurrent_reply') {
      history.mockImplementationOnce(async owner => {
        worldPlanAgentResponse({
          schema: 'dmb_agent_turn_request_v1', client_thread_id: crypto.randomUUID(), turn_id: crypto.randomUUID(),
          surface: {surface_id: 'plan', instance_id: 'other-tab'}, owner_scope: {kind: 'world', world_id: owner},
          primary_work: {kind: 'plan', object_id: savedAgentPlanId, expected_revision: 7, expected_revision_n: 7,
            expected_content_sha256: hash(source)},
          client_work_state: 'saved_clean', graph_request: {mode: 'none'}, graph_selection: null,
          message: 'Where is the keeper?',
        });
        return serverHistorySnapshot(owner);
      });
      readRevision.mockRejectedValueOnce(failure);
    } else if (mode === 'revision_failed') readRevision.mockRejectedValueOnce(failure);
    else if (mode === 'foreign_history') history.mockImplementationOnce(async owner => ({...serverHistorySnapshot(owner), world_id: 'world-foreign'}));
    else history.mockRejectedValueOnce(failure);
    fireEvent.click(send);
    await screen.findByText(mode === 'foreign_history' ? /prepared World conversation changed/ : /First Send verification unavailable/);
    if (mode === 'revision_failed') expect(transcript).not.toHaveBeenCalled();
    else await waitFor(() => expect(transcript).toHaveBeenCalledTimes(1));
    if (mode === 'concurrent_reply') await within(conversation).findByText('The keeper is below the black arch.');
    expect(within(conversation).queryByRole("article", {name: "Submitted message"})).toBeNull();
    expect(post).not.toHaveBeenCalled();
    expect(Object.keys(localStorage).filter(key => key.startsWith('dmb:world-plan-pending-ask:v1:'))).toEqual([]);
    expect(messageDungeonBuddyField(conversation)).toHaveValue('Invent a short section of possible visitors and put it on this Plan.');
    mounted.unmount();
    return;
  } else {
    fireEvent.click(send);
  }
  await waitFor(()=>expect(post,conversation.textContent??'').toHaveBeenCalledTimes(1));
  if(mode==='altered_boundary'){
    await screen.findByText(/server recorded this Ask as complete/);
    expect(screen.queryByRole('textbox',{name:'Suggestion text'})).not.toBeInTheDocument();
    expect(commands).not.toHaveBeenCalled();
    mounted.unmount();return;
  }
  if(mode==='wrong_work_revision'){
    await waitFor(()=>expect(document.body.textContent).toMatch(/response did not match this saved Plan|Reply details contained an invalid Graph-context receipt/));
    expect(screen.queryByRole('textbox',{name:'Suggestion text'})).not.toBeInTheDocument();
    expect(Object.keys(localStorage).filter(key=>key.startsWith('dmb:world-plan-pending-ask:v1:'))).toHaveLength(1);
    expect(commands).not.toHaveBeenCalled();mounted.unmount();return;
  }
  let suggestion=await screen.findByRole('textbox',{name:'Suggestion text'});
  expect(newConversation).toHaveBeenCalledTimes(1);expect(post).toHaveBeenCalledTimes(1);
  expect(suggestion).toHaveTextContent('A traveling keeper may ask about the lantern.');
  expect(suggestion.closest('[data-turn-id]')).toBeNull();
  expect(within(conversation).queryByText('A traveling keeper may ask about the lantern.')).not.toBeInTheDocument();
  if(mode==='newer_draft'){
    act(()=>editor.commands.insertContent(' Author added a newer sentence.'));
    await waitFor(()=>expect(screen.queryByRole('textbox',{name:'Suggestion text'})).not.toBeInTheDocument());
    await openPlanConversation();fireEvent.click(await screen.findByRole('button',{name:'Use current page placement'}));
    suggestion=await screen.findByRole('textbox',{name:'Suggestion text'});
  }
  if(mode==='move'){
    const originalFrom=review.capture.from;
    fireEvent.click(screen.getByRole('button',{name:'Move',exact:true}));
    act(()=>{editor.commands.setTextSelection(7);editor.view.focus();});
    // jsdom lacks :modal. The target is the page editor outside any dialog.
    const dom: HTMLElement = editor.view.dom;
    const closest = dom.closest.bind(dom);
    expect(closest('dialog')).toBeNull();
    const selector = vi.spyOn(dom, 'closest').mockImplementation(query =>
      closest(query === 'dialog:modal' ? 'dialog' : query));
    try {
      expect(fireEvent.keyDown(dom, {key:'Enter'})).toBe(false);
    } finally {
      selector.mockRestore();
    }
    await waitFor(()=>expect(review.capture.from).toBe(7));expect(review.capture.from).not.toBe(originalFrom);
    suggestion=screen.getByRole('textbox',{name:'Suggestion text'});
  }
  const suggestionEditor=(suggestion as any).editor;
  act(()=>{suggestionEditor.commands.setTextSelection(suggestionEditor.state.doc.content.size-1);suggestionEditor.commands.insertContent(' Keep this cue.');});
  const region=screen.getByRole('region',{name:'Suggestion review'});
  fireEvent.click(within(region).getByRole('button',{name:'Save',exact:true}));
  if(mode==='composed_lost_ack'){
    await waitFor(()=>expect(document.body.textContent).toContain('Lost confirmation'));
    vi.spyOn(editor.view, 'scrollToSelection').mockImplementation(()=>{});
    act(()=>editor.commands.undo());
    await openPlanConversation();
    const details=await screen.findByText('Trace',{selector:'summary'});
    if(!details.closest('details')?.open)fireEvent.click(details);
    const retry=screen.queryByRole('button',{name:'Retry exact confirm operation'});
    if(retry)fireEvent.click(retry);
    const acknowledge=await screen.findByRole('button',{name:'Acknowledge saved result'});
    fireEvent.click(acknowledge);
    await waitFor(()=>expect(Object.keys(localStorage).filter(key=>key.startsWith('dmb:plan-application-hold:'))).toHaveLength(0));
    await act(async()=>{await new Promise(resolve=>setTimeout(resolve,800));});
    expect(ordinary).not.toHaveBeenCalled();
    expect(await liveApi.getWorldOwnedPlanSnapshot(savedAgentPlanId)).toMatchObject({markdown:expect.stringContaining('Keep this cue.')});
    expect(screen.getByTestId('world-owned-plan-markdown-editor')).not.toHaveTextContent('Keep this cue.');
    mounted.unmount();return;
  }
  if(mode==='lost_confirm'||mode==='lost_confirm_newer'||mode==='lost_before_commit'){
    await waitFor(()=>expect(document.body.textContent).toContain('Lost confirmation'));
    expect(Object.keys(localStorage).filter(key=>key.startsWith('dmb:plan-application-hold:'))).toHaveLength(1);
    mounted.unmount();mounted=render(tree());await screen.findByTestId('world-owned-plan-markdown-editor');await openPlanConversation();
    fireEvent.click(await screen.findByText('Trace', {selector: 'summary'}));
    expect(commands.mock.calls.filter(call=>call[2].operation==='confirm')).toHaveLength(1);
    expect(ordinary).not.toHaveBeenCalled();
    if(mode==='lost_before_commit')fireEvent.click(await screen.findByRole('button',{name:'Retry exact confirm operation'}));
    await waitFor(()=>expect(review?.state).toBe('applied'));
    if(mode==='lost_confirm_newer'){
      const recoveredEditor=(screen.getByTestId('world-owned-plan-markdown-editor').querySelector('.ProseMirror') as any).editor;
      act(()=>recoveredEditor.commands.insertContent(' A newer local sentence after the saved proposal.'));
    }
    const acknowledge=await screen.findByRole('button',{name:'Acknowledge saved result'});fireEvent.click(acknowledge);
  }
  await waitFor(()=>expect(review?.state).toBe('applied'));
  await waitFor(()=>expect(Object.keys(localStorage).filter(key=>key.startsWith('dmb:plan-application-hold:'))).toHaveLength(0));
  expect(screen.getByTestId('world-owned-plan-markdown-editor')).toHaveTextContent('Keep this cue.');
  if(mode==='newer_draft')expect(screen.getByTestId('world-owned-plan-markdown-editor')).toHaveTextContent('Author added a newer sentence.');
  if(mode==='lost_confirm_newer')expect(screen.getByTestId('world-owned-plan-markdown-editor')).toHaveTextContent('A newer local sentence after the saved proposal.');
  expect(commands.mock.calls.filter(call=>call[2].operation==='confirm')).toHaveLength(mode==='lost_before_commit'?2:1);
  if(mode==='lost_before_commit')expect(new Set(commands.mock.calls.filter(call=>call[2].operation==='confirm').map(call=>call[2].command_id)).size).toBe(1);
  expect(ordinary).not.toHaveBeenCalled();
  if (composed) {
    const slotPrepare = commands.mock.calls.find(call => call[2].operation === 'prepare_slot')?.[2];
    expect(slotPrepare?.operation).toBe('prepare_slot');
    if (slotPrepare?.operation !== 'prepare_slot') throw new Error('Missing composed Prepare.');
    expect(slotPrepare.after_markdown).toBe(source.replace('\n\n## Retained heading',
      '\n\nA traveling keeper may ask about the lantern. Keep this cue.\n\n## Retained heading'));
    expect(slotPrepare.after_page_presentation.items[0]).toMatchObject({id:'row',min_height:160,slots:[
      {id:'left',width:7,blocks:[{id:'left-block'}]}, {id:'right',width:5,blocks:[{id:'right-block'}, {kind:'block'}]},
    ]});
    vi.spyOn(editor.view, 'scrollToSelection').mockImplementation(()=>{});
    act(()=>editor.commands.undo());
    expect(screen.getByTestId('world-owned-plan-markdown-editor')).not.toHaveTextContent('Keep this cue.');
    act(()=>editor.commands.redo());
    expect(screen.getByTestId('world-owned-plan-markdown-editor')).toHaveTextContent('Keep this cue.');
  }
  mounted.unmount();mounted=render(tree());await screen.findByTestId('world-owned-plan-markdown-editor');
  expect(screen.getByTestId('world-owned-plan-markdown-editor')).toHaveTextContent('Keep this cue.');
  expect(post).toHaveBeenCalledTimes(1);expect(commands.mock.calls.filter(call=>call[2].operation==='confirm')).toHaveLength(mode==='lost_before_commit'?2:1);
  mounted.unmount();
});


function OpenPlanTour() {
  const tour = useGuidedTour();
  return <button onClick={tour?.open}>Open Plan walkthrough</button>;
}
function ResumedPlanPage() {
  return <GuidedTourProvider worldId={worldId}><VerifiedPlanPage /><OpenPlanTour /></GuidedTourProvider>;
}
async function resumedPlanFixture(phase: 'running' | 'paused' = 'running') {
  planEncounterCapture.context = null;
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const prior = await liveApi.getWorldOwnedPlanCommittedRevision(record.document_id);
  const committed = {...prior, has_divergent_working_copy:false};
  const read = vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue(committed);
  read.mockClear();
  let walkthrough = createWalkthrough(worldId, 'sheep', 'resumed-plan-tour', '2026-10-28T00:00:00Z');
  walkthrough = reduceTour(walkthrough, {kind:'bind',pin:{kind:'plan',worldId,objectId:record.document_id,revision:committed.revision_n,revisionId:committed.work_revision_id,digest:committed.content_sha256}});
  if (phase === 'paused') walkthrough = reduceTour(walkthrough,{kind:'phase',phase});
  writeWalkthrough(localStorage,walkthrough,null);
  const location = `/plan?world=${worldId}&documentId=${record.document_id}`;
  const mount = () => render(<SelectedWorldProvider locationSnapshot={location}><ResumedPlanPage /></SelectedWorldProvider>);
  return {committed, read, mount};
}

it('reverifies a resumed clean Plan on mount/remount without opening Play or writing, and only observes an existing Plan', async () => {
  const {committed,read,mount}=await resumedPlanFixture();
  const write=vi.spyOn(liveApi,'commitWorldOwnedPlanMarkdownWrite');
  const first=mount();
  await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
  expect(read).toHaveBeenCalledOnce();
  expect(screen.queryByRole('heading',{name:'Play this Plan'})).not.toBeInTheDocument();
  await waitFor(()=>expect(readWalkthrough(localStorage,worldId)?.record.steps.plan.state).toBe('existing'));
  expect(readWalkthrough(localStorage,worldId)?.record.steps.mechanics.evidence).toEqual([]);
  expect(readWalkthrough(localStorage,worldId)?.record.steps.adoption.evidence).toEqual([]);
  first.unmount();planEncounterCapture.context=null;mount();
  await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
  expect(read).toHaveBeenCalledTimes(2);expect(write).not.toHaveBeenCalled();
});

it('does not verify paused guidance until Resume and does not open a Play dialog', async () => {
  const {committed,read,mount}=await resumedPlanFixture('paused');
  const stringify = vi.spyOn(JSON, 'stringify');
  try {
    mount();
    await screen.findByTestId('world-owned-plan-markdown-editor');
    await waitFor(()=>expect(screen.getByTestId('world-plan-start-play')).toBeEnabled());
    expect(stringify.mock.calls.some(([value]) => Array.isArray(value)
      && value.includes(worldId) && value.includes(currentTwoScenePlanMarkdown))).toBe(false);
  } finally {
    stringify.mockRestore();
  }
  expect(read).not.toHaveBeenCalled();expect(planEncounterCapture.context?.verifiedPlan).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'Open Plan walkthrough'}));
  fireEvent.click(screen.getByRole('button',{name:'Resume',exact:true}));
  await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
  expect(read).toHaveBeenCalledOnce();expect(screen.queryByRole('heading',{name:'Play this Plan'})).not.toBeInTheDocument();
});

it.each(['world','revision','hash','body','working-copy','inactive','campaign','work-id'] as const)(
  'refuses resumed Plan verification with mismatched %s and does not automatically retry',async mode=>{
    const {committed,read,mount}=await resumedPlanFixture();
    const changed={...committed};
    if(mode==='world')changed.world_id='different-world';
    if(mode==='revision')changed.object_revision++;
    if(mode==='hash')changed.content_sha256='e'.repeat(64);
    if(mode==='body')changed.markdown+='Changed text';
    if(mode==='working-copy')changed.has_divergent_working_copy=true;
    if(mode==='inactive')changed.status='trashed';
    if(mode==='campaign')changed.campaign_id='foreign-campaign';
    if(mode==='work-id')changed.work_revision_id='not-an-immutable-uuid';
    read.mockResolvedValue(changed);mount();
    await screen.findByTestId('world-plan-start-play-error');
    expect(planEncounterCapture.context?.verifiedPlan).toBeNull();
    await act(async()=>{});expect(read).toHaveBeenCalledOnce();
    expect(readWalkthrough(localStorage,worldId)?.record.steps.mechanics.evidence).toEqual([]);
    read.mockResolvedValue(committed);fireEvent.click(screen.getByTestId('world-plan-start-play'));
    await screen.findByRole('heading',{name:'Play this Plan'});
    expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id);
    // Session preparation also performs its own read; no background retry happened before this explicit click.
  },
);

it.each(['edit','location','unmount','pause'] as const)('drops a resumed Plan reply after %s',async mode=>{
 const {committed,read,mount}=await resumedPlanFixture();let resolve!:(v:WorldOwnedCommittedRevisionV2)=>void;
 read.mockImplementationOnce(()=>new Promise(r=>{resolve=r;}));const mounted=mount();
 await waitFor(()=>expect(read).toHaveBeenCalledOnce());
 if(mode==='edit')act(()=>capturedPlanControls().changeTitle({target:{value:'New unsaved draft'}}));
 if(mode==='location')window.history.replaceState({},'',`/plan?world=other&documentId=${savedAgentPlanId}`);
 if(mode==='unmount')mounted.unmount();
 if(mode==='pause'){fireEvent.click(screen.getByRole('button',{name:'Open Plan walkthrough'}));fireEvent.click(screen.getByRole('button',{name:'Pause',exact:true}));await screen.findByText('Guidance paused');}
 await act(async()=>resolve(committed));
 expect(planEncounterCapture.context?.verifiedPlan).toBeNull();
 expect(readWalkthrough(localStorage,worldId)?.record.steps.plan.evidence).toEqual([]);
 if(mode==='edit')expect(JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)!).title).toBe('New unsaved draft');
});

it('restarts pending verification for the new walkthrough and rejects the old reply',async()=>{
 const {committed,read,mount}=await resumedPlanFixture();let resolve!:(v:WorldOwnedCommittedRevisionV2)=>void;
 read.mockImplementationOnce(()=>new Promise(r=>{resolve=r;}));mount();await waitFor(()=>expect(read).toHaveBeenCalledOnce());
 fireEvent.click(screen.getByRole('button',{name:'Open Plan walkthrough'}));fireEvent.click(screen.getByRole('button',{name:'Restart guidance',exact:true}));
 await waitFor(()=>expect(read).toHaveBeenCalledTimes(2));
 await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
 await act(async()=>resolve({...committed,world_id:'old-foreign-world'}));
 expect(screen.queryByTestId('world-plan-start-play-error')).not.toBeInTheDocument();
 expect(readWalkthrough(localStorage,worldId)?.record.id).not.toBe('resumed-plan-tour');
});

it('manual preview supersedes a pending background refusal and later refusal clears cached scope',async()=>{
 const {committed,read,mount}=await resumedPlanFixture();let reject!:(v:Error)=>void;
 read.mockImplementationOnce(()=>new Promise((_,r)=>{reject=r;}));mount();await waitFor(()=>expect(read).toHaveBeenCalledOnce());
 fireEvent.click(screen.getByTestId('world-plan-start-play'));await screen.findByRole('heading',{name:'Play this Plan'});
 await act(async()=>reject(new Error('Earlier background failure')));
 expect(screen.queryByTestId('world-plan-start-play-error')).not.toBeInTheDocument();
 expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id);
 // Close the preview, then explicitly check again against a now-refused owner result.
 fireEvent.keyDown(document,{key:'Escape'});
 await waitFor(()=>expect(screen.queryByRole('heading',{name:'Play this Plan'})).not.toBeInTheDocument());
 read.mockResolvedValue({...committed,has_divergent_working_copy:true});fireEvent.click(screen.getByTestId('world-plan-start-play'));
 await screen.findByTestId('world-plan-start-play-error');
 expect(planEncounterCapture.context?.verifiedPlan).toBeNull();
});


it('cancels a pending background read when another tab replaces the running walkthrough',async()=>{
 const {committed,read,mount}=await resumedPlanFixture();let resolve!:(v:WorldOwnedCommittedRevisionV2)=>void;
 read.mockImplementationOnce(()=>new Promise(r=>{resolve=r;}));mount();await waitFor(()=>expect(read).toHaveBeenCalledOnce());
 const retained=readWalkthrough(localStorage,worldId)!;
 writeWalkthrough(localStorage,createWalkthrough(worldId,'sheep','other-tab-walk','2026-10-28T01:00:00Z'),retained);
 act(()=>window.dispatchEvent(new StorageEvent('storage',{key:`dmb:guided-journey:v1:${worldId}:current`})));
 await waitFor(()=>expect(read).toHaveBeenCalledTimes(2));
 await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
 await act(async()=>resolve({...committed,world_id:'old-foreign-world'}));
 expect(screen.queryByTestId('world-plan-start-play-error')).not.toBeInTheDocument();
 expect(readWalkthrough(localStorage,worldId)?.record.id).toBe('other-tab-walk');
});


it('rechecks on pause/resume and clears a previously cached pin when the owner refuses it',async()=>{
 const {committed,read,mount}=await resumedPlanFixture();mount();
 await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
 fireEvent.click(screen.getByRole('button',{name:'Open Plan walkthrough'}));
 fireEvent.click(screen.getByRole('button',{name:'Pause',exact:true}));await screen.findByText('Guidance paused');
 read.mockRejectedValue(new Error('Owner temporarily unavailable. Use Start Play to retry verification.'));
 fireEvent.click(screen.getByRole('button',{name:'Resume',exact:true}));
 await screen.findByTestId('world-plan-start-play-error');
 expect(planEncounterCapture.context?.verifiedPlan).toBeNull();
 await act(async()=>{});expect(read).toHaveBeenCalledTimes(2);
});


it('opens the ordinary Statblocks projection from the exact Plan generation step without dispatching or saving',async()=>{
 const {committed}=await resumedPlanFixture();const retained=readWalkthrough(localStorage,worldId)!;
 writeWalkthrough(localStorage,reduceTour(retained.record,{kind:'move',index:3}),retained);
 const generate=vi.spyOn(liveApi,'generateThreatDraftCandidate'),save=vi.spyOn(liveApi,'commitWorldOwnedPlanMarkdownWrite');
 const location=`/plan?world=${worldId}&documentId=${savedAgentPlanId}`;
 render(<SelectedWorldProvider locationSnapshot={location}><AgentInteractionProvider><AskPluginSlotProvider><GuidedTourProvider worldId={worldId}><PlanSurfacePage/><LegacyProjectionHostAdapter/><OpenPlanTour/></GuidedTourProvider></AskPluginSlotProvider></AgentInteractionProvider></SelectedWorldProvider>);
 await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
 fireEvent.click(screen.getByRole('button',{name:'Open Plan walkthrough'}));fireEvent.click(await screen.findByRole('button',{name:'Open Statblocks',exact:true}));
 await screen.findByTestId('create-and-generate-submit');
 expect(screen.getByTestId('create-and-generate-submit')).toHaveAttribute('data-guided-control','generation');
 expect(generate).not.toHaveBeenCalled();expect(save).not.toHaveBeenCalled();
 expect(readWalkthrough(localStorage,worldId)?.record.steps.generation.state).not.toBe('completed');
});

it('opens the real saved Plan preview through guidance without starting a Run or saving',async()=>{
 const {committed,mount}=await resumedPlanFixture();
 const retained=readWalkthrough(localStorage,worldId)!;
 writeWalkthrough(localStorage,reduceTour(retained.record,{kind:'move',index:2}),retained);
 const save=vi.spyOn(liveApi,'commitWorldOwnedPlanMarkdownWrite');
 mount();await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
 fireEvent.click(screen.getByRole('button',{name:'Open Plan walkthrough'}));
 fireEvent.click(await screen.findByRole('button',{name:'Open saved Plan preview'}));
 await screen.findByRole('heading',{name:'Play this Plan'});
 expect(screen.queryByRole('complementary',{name:'Guided journey'})).not.toBeInTheDocument();
 expect(window.location.pathname).toBe('/plan');expect(save).not.toHaveBeenCalled();
 expect(readWalkthrough(localStorage,worldId)?.record.bindings.run).toBeUndefined();
 expect(readWalkthrough(localStorage,worldId)?.record.steps.play.evidence).toEqual([]);
});
it('does not open a late guided Plan preview after guidance restarts',async()=>{
 const {committed,read,mount}=await resumedPlanFixture();const retained=readWalkthrough(localStorage,worldId)!;
 writeWalkthrough(localStorage,reduceTour(retained.record,{kind:'move',index:2}),retained);
 mount();await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
 let release!:(value:WorldOwnedCommittedRevisionV2)=>void;
 read.mockImplementationOnce(()=>new Promise(resolve=>{release=resolve;}));
 fireEvent.click(screen.getByRole('button',{name:'Open Plan walkthrough'}));fireEvent.click(await screen.findByRole('button',{name:'Open saved Plan preview'}));
 await waitFor(()=>expect(release).toBeTypeOf('function'));
 fireEvent.click(screen.getByRole('button',{name:'Restart guidance'}));await waitFor(()=>expect(readWalkthrough(localStorage,worldId)?.record.id).not.toBe('resumed-plan-tour'));
 await act(async()=>{release(committed);});expect(screen.queryByRole('heading',{name:'Play this Plan'})).not.toBeInTheDocument();
 expect(readWalkthrough(localStorage,worldId)?.record.bindings.run).toBeUndefined();
});


it('rejects a changed bound Plan before replacing the current editor and URL through guidance',async()=>{
 const {committed,mount}=await resumedPlanFixture();
 const original=await liveApi.getWorldOwnedPlanSnapshot(savedAgentPlanId);
 const otherId='99999999-9999-4999-8999-999999999999',otherWork='88888888-8888-4888-8888-888888888888';
 const other={...original,record:{...original.record,document_id:otherId,title:'Other saved Plan'}};
 vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockImplementation(async id=>id===otherId?other:original);
 vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockImplementation(async id=>id===otherId?{...committed,document_id:otherId,work_revision_id:otherWork}:committed);
 vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({schema_version:'dmb_workspace_document_registry_v2',scope_mode:'world',world_id:worldId,records:[original.record,other.record]});
 const old=readWalkthrough(localStorage,worldId)!;
 let walk=createWalkthrough(worldId,'sheep','bound-plan-drift','2026-10-28T00:00:00Z');
 walk=reduceTour(walk,{kind:'bind',pin:{kind:'plan',worldId,objectId:otherId,revision:committed.revision_n,revisionId:otherWork,digest:'c'.repeat(64)}});walk=reduceTour(walk,{kind:'move',index:2});writeWalkthrough(localStorage,walk,old);
 mount();await waitFor(()=>expect(planEncounterCapture.context?.verifiedPlan?.workRevisionId).toBe(committed.work_revision_id));
 fireEvent.click(screen.getByRole('button',{name:'Open Plan walkthrough'}));fireEvent.click(await screen.findByRole('button',{name:'Open the bound plan'}));
 await screen.findByText(/exact bound Plan version is unavailable/);
 expect(screen.getByLabelText('Load Adventure')).toHaveValue(savedAgentPlanId);expect(new URLSearchParams(window.location.search).get('documentId')).toBe(savedAgentPlanId);
 expect(readWalkthrough(localStorage,worldId)?.record.bindings.plan?.objectId).toBe(otherId);
});
it("blocks a retained exact draft on guided route entry", async () => {
 await resumedPlanFixture();
 const old = readWalkthrough(localStorage,worldId)!;
 writeWalkthrough(localStorage,{...old.record,index:2},old);
 const key = planDocumentDraftKey(worldPlanLocalDraftKey(worldId), savedAgentPlanId);
 const draft = JSON.stringify({ schema_version:"dmb_plan_promotion_recovery_v2", scope_mode:"world", world_id:worldId,
   history_scope: "local_operator", document_id:savedAgentPlanId, title:"Unsaved", markdown:"Private", revision:7 });
 localStorage.setItem(key,draft);
 function MarkRoute(){const registry=useTourNavigationRegistry();useLayoutEffect(()=>{registry?.beginDestination(navigationScope(readWalkthrough(localStorage,worldId)!.record,0)!);},[registry]);return null;}
 render(<SelectedWorldProvider locationSnapshot={window.location.pathname+window.location.search}><GuidedTourProvider worldId={worldId}><MarkRoute/><VerifiedPlanPage/></GuidedTourProvider></SelectedWorldProvider>);
 await screen.findByText(/Open the Plan directly/);
 expect(localStorage.getItem(key)).toBe(draft);
 expect(screen.queryByLabelText("Adventure title")).not.toBeInTheDocument();
});

it('refuses an unavailable exact Plan version on guided route entry before admitting a newer snapshot',async()=>{
 const {committed}=await resumedPlanFixture();const old=readWalkthrough(localStorage,worldId)!;
 const walk={...old.record,index:2,bindings:{plan:{...old.record.bindings.plan!,revision:committed.revision_n-1}}};writeWalkthrough(localStorage,walk,old);
 function MarkRoute(){const registry=useTourNavigationRegistry();useLayoutEffect(()=>{registry?.beginDestination(navigationScope(readWalkthrough(localStorage,worldId)!.record,0)!);},[registry]);return null;}
 render(<SelectedWorldProvider locationSnapshot={window.location.pathname+window.location.search}><GuidedTourProvider worldId={worldId}><MarkRoute/><VerifiedPlanPage/></GuidedTourProvider></SelectedWorldProvider>);
 await screen.findByText(/exact bound Plan version is unavailable/);
 expect(readWalkthrough(localStorage,worldId)?.record.bindings.plan?.revision).toBe(committed.revision_n-1);
 expect(readWalkthrough(localStorage,worldId)?.record.bindings.run).toBeUndefined();
});

it.each(['restart','step'])('cancels a pending guided routed Plan after %s before publishing its editor',async kind=>{
 const {committed}=await resumedPlanFixture();const old=readWalkthrough(localStorage,worldId)!;
 writeWalkthrough(localStorage,{...old.record,index:2},old);
 const original=await liveApi.getWorldOwnedPlanSnapshot(savedAgentPlanId);let release!:(value:typeof original)=>void;
 vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockReturnValueOnce(new Promise(resolve=>{release=resolve;}));
 function MarkRoute(){const registry=useTourNavigationRegistry();useLayoutEffect(()=>{registry?.beginDestination(navigationScope(readWalkthrough(localStorage,worldId)!.record,0)!);},[registry]);return null;}
 render(<SelectedWorldProvider locationSnapshot={window.location.pathname+window.location.search}><GuidedTourProvider worldId={worldId}><MarkRoute/><VerifiedPlanPage/></GuidedTourProvider></SelectedWorldProvider>);
 await waitFor(()=>expect(release).toBeTypeOf('function'));
 const retained=readWalkthrough(localStorage,worldId)!;
 writeWalkthrough(localStorage,kind==='restart'?createWalkthrough(worldId,'sheep','replacement','2026-10-28T01:00:00Z'):reduceTour(retained.record,{kind:'move',index:3}),retained);
 await act(async()=>release(original));await screen.findByText(/Guided navigation canceled/);
 expect(screen.queryByDisplayValue(original.markdown)).not.toBeInTheDocument();expect(readWalkthrough(localStorage,worldId)?.record.bindings.run).toBeUndefined();
 expect(committed.document_id).toBe(savedAgentPlanId);
});
it.each(["exact", "altered prepare", "altered commit", "lost acknowledgement", "lost acknowledgement then Undo"] as const)(
  "handles a %s receipt for a layout-only Plan row", async receipt => {
  const markdown = "First paragraph.\n\nSecond paragraph.\n";
  const record = mockSavedPlanForAgent(savedAgentPlanId, 7, 7, markdown);
  const digest = createHash("sha256").update(markdown).digest("hex");
  const path = record.target_relpath!;
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async request => ({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: savedAgentPlanId,
    title: record.title,
    target_relpath: path,
    target_display_path: path,
    registry_revision: request.expected_revision ?? 7,
    page_presentation_sha256: receipt === "altered prepare" ? "f".repeat(64)
      : presentationFingerprint(request.page_presentation) ?? undefined,
    file_exists: true,
    writer_ok: true,
    writer_confirm_token: "layout-confirmation",
    warnings: [],
    diagnostics: [],
  }));
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockImplementation(async request => {
    const revision = (request.expected_revision ?? 7) + 1;
    const saved = { ...record, revision };
    const fingerprint = presentationFingerprint(request.page_presentation) ?? undefined;
    const priorCommitted = await liveApi.getWorldOwnedPlanCommittedRevision(savedAgentPlanId);
    vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue({
      ...priorCommitted, object_revision: revision, content_sha256: digest, has_divergent_working_copy: false,
    });
    vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({
      schema_version: "dmb_workspace_document_snapshot_v2", record: saved, markdown,
      content_sha256: digest, loaded_revision: revision, file_exists: true, file_fingerprint: "postgres",
      page_presentation: request.page_presentation, page_presentation_sha256: fingerprint,
    });
    if (receipt.startsWith("lost acknowledgement") && revision === 8) {
      throw new Error("Network disconnected after the write.");
    }
    return {
      schema_version: "dmb_tiptap_markdown_write_commit_v2", scope_mode: "world", world_id: worldId,
      document_id: savedAgentPlanId, title: record.title, target_relpath: path, target_display_path: path,
      registry_revision: revision, committed_revision: revision, committed_record: saved,
      normalized_content_sha256: digest, page_presentation_sha256: receipt === "altered commit" ? "f".repeat(64) : fingerprint,
      writer_ok: true, diagnostics: [],
    };
  });
  const tree = <SelectedWorldProvider locationSnapshot={window.location.pathname + window.location.search}>
    <AgentEnabledPlanPage />
  </SelectedWorldProvider>;
  const surface = () => screen.getByTestId("world-owned-plan-markdown-editor");
  const mounted = render(tree);
  const compose = await screen.findByRole("button", { name: "Compose layout" });
  fireEvent.click(compose);
  const twoColumns = await screen.findByRole("button", { name: "Two-column row" });
  await waitFor(() => expect(twoColumns).toBeEnabled());
  fireEvent.click(twoColumns);
  const editor = (surface().querySelector(".ProseMirror") as HTMLElement & { editor: Editor }).editor;
  expect(surface().querySelectorAll("[data-page-row]")).toHaveLength(1);
  const rowBeforeUndo = editor.state.doc.firstChild?.toJSON();
  if (receipt === "exact") {
    fireEvent.click(screen.getByRole("button", { name: "New Adventure" }));
    expect(screen.getByText("Save or resolve this Plan’s layout draft before opening another Plan.")).toBeInTheDocument();
    expect(surface().querySelectorAll("[data-page-row]")).toHaveLength(1);
    expect(JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)!).document_id).toBe(savedAgentPlanId);
  }
  act(() => { editor.commands.undo(); });
  expect(surface().querySelector("[data-page-row]")).toBeNull();
  act(() => { editor.commands.redo(); });
  expect(surface().querySelectorAll("[data-page-row]")).toHaveLength(1);
  expect(editor.state.doc.firstChild?.toJSON()).toEqual(rowBeforeUndo);
  fireEvent.click(screen.getByRole("button", { name: "Save Adventure" }));
  if (receipt === "altered prepare" || receipt === "altered commit") {
    await screen.findByText(receipt === "altered prepare"
      ? "Plan write could not be prepared." : "Commit receipt did not preserve World-owned Plan scope.");
    expect(commit).toHaveBeenCalledTimes(receipt === "altered prepare" ? 0 : 1);
    expect(screen.queryByText("Saved to this World.")).not.toBeInTheDocument();
    const recovery = JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)!);
    expect(recovery.page_presentation.items[0].kind).toBe("row");
    expect(recovery.pending_write.page_presentation_sha256).toBe(recovery.page_presentation_sha256);
    return;
  }
  if (receipt.startsWith("lost acknowledgement")) {
    await screen.findByText("Network disconnected after the write.");
    if (receipt === "lost acknowledgement then Undo") {
      act(() => { editor.commands.undo(); });
      expect(surface().querySelector("[data-page-row]")).toBeNull();
    }
    fireEvent.click(screen.getByRole("button", { name: "Retry save" }));
  }
  await screen.findByText("Saved to this World.");
  if (receipt === "lost acknowledgement then Undo") {
    expect(commit).toHaveBeenCalledTimes(2);
    const initialRow = commit.mock.calls[0][0].page_presentation?.items[0];
    const wrapperFree = commit.mock.calls[1][0].page_presentation?.items;
    expect(initialRow?.kind).toBe("row");
    const initialIds = initialRow?.kind === "row" ? initialRow.slots.flatMap(slot => slot.blocks.map(block => block.id)) : [];
    expect(wrapperFree?.map(block => block.id)).toEqual(initialIds);
    expect(wrapperFree?.map(block => block.kind)).toEqual(["block", "block"]);
    expect(commit.mock.calls[1][0]).toMatchObject({ markdown, expected_revision: 8 });
    return;
  }
  expect(commit).toHaveBeenCalledTimes(1);
  const layout = commit.mock.calls[0][0].page_presentation;
  expect(layout?.items[0]).toMatchObject({ kind: "row", slots: [{ width: 6 }, { width: 6 }] });
  expect(prepare).toHaveBeenCalledWith(expect.objectContaining({
    document_id: savedAgentPlanId, markdown, expected_revision: 7, page_presentation: layout,
  }));
  expect(commit).toHaveBeenCalledWith(expect.objectContaining({
    document_id: savedAgentPlanId, markdown, expected_revision: 7, page_presentation: layout,
  }));
  mounted.unmount();
  localStorage.clear();
  const cold = render(tree);
  await waitFor(() => expect(surface().querySelectorAll("[data-page-row]")).toHaveLength(1));
  expect(surface().querySelector("[data-page-row]")).toHaveTextContent("First paragraph.Second paragraph.");
  if (receipt === "exact") {
    cold.unmount();
    const composed = await liveApi.getWorldOwnedPlanSnapshot(savedAgentPlanId);
    const other = worldPlanRecord("other-plain-plan", worldId, 1);
    const prior = { ...composed, record: other, loaded_revision: other.revision,
      page_presentation: undefined, page_presentation_sha256: undefined };
    vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockImplementation(async id =>
      id === savedAgentPlanId ? composed : prior);
    vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({
      schema_version: "dmb_workspace_document_registry_v2",
      scope_mode: "world", world_id: worldId, records: [composed.record, other],
    });
    const reopen = `/plan?world=${worldId}&documentId=${other.document_id}`;
    window.history.replaceState({}, "", reopen);
    localStorage.clear();
    // Use a fresh mount so the other Plan starts in its ordinary editor schema.
    const sourceView = render(<SelectedWorldProvider locationSnapshot={reopen}><AgentEnabledPlanPage /></SelectedWorldProvider>);
    const scoped = within(sourceView.container);
    const source = await scoped.findByRole("button", { name: "Edit Markdown source", exact: true });
    await waitFor(() => expect(source).toBeEnabled());
    fireEvent.click(source);
    await scoped.findByRole("textbox", { name: "Plan Markdown" });
    await chooseAdventure(savedAgentPlanId, scoped.getByLabelText("Load Adventure"));
    await waitFor(() => expect(scoped.getByTestId("world-owned-plan-markdown-editor").querySelector("[data-page-row]")).not.toBeNull());
    expect(scoped.getByRole("button", { name: "Edit Markdown source", exact: true })).toBeDisabled();
    expect(scoped.queryByRole("textbox", { name: "Plan Markdown" })).not.toBeInTheDocument();
  }
});

it("never assigns an ownerless Plan to a signed-in account or keeps an editor through account changes", async () => {
  mockSavedPlanForAgent();
  const {records:[world]} = await liveApi.listWorldContainers();
  vi.spyOn(liveApi,"getHostedWorldContainer").mockResolvedValue(world);
  const auth = vi.spyOn(hostedAuth,"useHostedAuthStatus").mockReturnValue({
    status:"authenticated",subject:"current-account",displayName:null,
  });
  const key = worldPlanLocalDraftKey(world.world_id);
  const raw = JSON.stringify({schema_version:"dmb_plan_promotion_recovery_v2",scope_mode:"world",world_id:world.world_id,
    document_id:null,title:"Unassigned",markdown:"Private notes",revision:null});
  localStorage.setItem(key,raw);
  window.history.replaceState({}, "", "/plan?world="+world.world_id);
  const tree = () => <SelectedWorldProvider locationSnapshot={getAppLocationSnapshot()}><AgentEnabledPlanPage /></SelectedWorldProvider>;
  const view = render(tree());
  await waitFor(()=>expect(screen.getByLabelText("Adventure title")).toHaveValue(""));
  fireEvent.change(screen.getByLabelText("Adventure title"),{target:{value:"My notes"}});
  expect(screen.getByLabelText("Adventure title")).toHaveValue("My notes");
  auth.mockReturnValue({status:"authenticated",subject:"other-account",displayName:null});
  view.rerender(tree());
  await waitFor(()=>expect(screen.getByLabelText("Adventure title")).toHaveValue(""));
  expect(localStorage.getItem(key)).toBe(raw);
});

it('opens bound combat for this card and drops stale responses after navigation', async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  const api = await import('../combat/sceneTemplatesApi');
  const encounter = 'e0078deb-b5d5-4d39-9b30-ad3c192198cb';
  const view = (sceneId: string, count: number) => ({
    scene_present: true,
    binding: {schema_version: 'dmb_scene_template_binding_v1', world_id: worldId, encounter_id: encounter,
      origin: {document_id: savedAgentPlanId, scene_id: sceneId}},
    encounter: {world_id: worldId, encounter_id: encounter, draft: {entities: Array(count).fill({})}},
  } as unknown as import('../combat/sceneTemplatesApi').SceneTemplateView);
  const get = vi.spyOn(api,'getSceneTemplate').mockResolvedValue(view('scene:arrival', 2));
  render(<SelectedWorldProvider locationSnapshot={window.location.pathname + window.location.search}>
    <VerifiedPlanPage />
  </SelectedWorldProvider>);
  const link = await screen.findByRole('link', {name:'Open combat (2)'});
  expect(screen.getByRole('region', {name:'Focused card'})).toContainElement(link);
  expect(link).toHaveAttribute('href', '/combat?world=' + worldId + '&encounter=' + encounter);
  const {refreshCardEncounter} = await import('../combat/CardCombatLink');
  const card = {worldId, documentId:savedAgentPlanId, sceneId:'scene:arrival'};
  let rejectOld!: (reason: Error) => void;
  get.mockImplementationOnce(() => new Promise((_, reject) => {rejectOld = reject;}));
  fireEvent.focus(window);
  get.mockResolvedValue(view(card.sceneId, 3));
  act(() => refreshCardEncounter(card));
  await screen.findByRole('link', {name:'Open combat (3)'});
  await act(async () => rejectOld(new Error('Old focus request failed')));
  expect(screen.getByRole('link', {name:'Open combat (3)'})).toBeInTheDocument();
  let finish!: (result: ReturnType<typeof view>) => void;
  get.mockImplementationOnce(() => new Promise(resolve => {finish = resolve;})).mockResolvedValue(null);
  act(() => refreshCardEncounter(card));
  fireEvent.click(screen.getByRole('button', {name:'Show card: Warehouse'}));
  await waitFor(() => expect(get).toHaveBeenCalledWith({...card, sceneId:'scene:warehouse'}));
  await act(async () => finish(view(card.sceneId, 4)));
  expect(screen.queryByRole('link', {name:/Open combat/})).toBeNull();
  get.mockResolvedValue(view('scene:warehouse', 5));
  fireEvent.click(screen.getByRole('button', {name:'Show card: Arrival'}));
  await waitFor(() => expect(get).toHaveBeenLastCalledWith(card));
  expect(screen.queryByRole('link', {name:/Open combat/})).toBeNull();
  get.mockResolvedValue(view(card.sceneId, 0));
  act(() => refreshCardEncounter(card));
  fireEvent.click(await screen.findByRole('link', {name:'Open combat (0)'}));
  expect(window.location.pathname + window.location.search).toBe('/combat?world=' + worldId + '&encounter=' + encounter);
  expect(screen.getByTestId('world-owned-plan-editor')).toBeInTheDocument();
});

it('skips bound combat lookups on guest cards even after focus', async () => {
  mockSavedPlanForAgent(savedAgentPlanId, 7, 7, currentTwoScenePlanMarkdown);
  vi.spyOn(await import('../guestWorld/guestBuildSession'), 'guestBuildActive').mockReturnValue(true);
  const get = vi.spyOn(await import('../combat/sceneTemplatesApi'), 'getSceneTemplate').mockResolvedValue(null);
  render(<SelectedWorldProvider locationSnapshot={window.location.pathname + window.location.search}>
    <VerifiedPlanPage />
  </SelectedWorldProvider>);
  await screen.findByRole('region', {name:'Focused card'});
  fireEvent.focus(window);
  expect(get).not.toHaveBeenCalled();
});
