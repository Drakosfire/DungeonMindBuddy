import * as markdownSafety from "../tiptap/markdown/semanticMarkdownSafety";
import type { Editor } from "@tiptap/core";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { AgentInteractionProvider } from "../agentInteraction/AgentInteractionProvider";
import { useAgentInteraction } from "../agentInteraction/useAgentInteraction";
import * as liveApi from "../api/liveApi";
import * as authoring from "./planPlayableAuthoring";
import * as playable from "../tiptap/playable/playableStructureIndex";
import type { WorldOwnedPlanRecordV2 } from "../api/types";
import { SelectedWorldProvider } from "../selectedWorld/SelectedWorldContext";
import { SurfaceContextProvider } from "../surfaceInteraction/contextHost";
import { PeekRegionProvider } from "../surfaceInteraction/peekHost";
import type { SurfaceInteractionPublication } from "../surfaceInteraction/types";
import { PlanSurfacePage } from "./PlanSurfacePage.testHost";

const worldId = "edit-host-world";
let currentPublication: SurfaceInteractionPublication | null = null;

function PublicationWitness() {
  currentPublication = useAgentInteraction().surfaceInteractionPublication;
  return <output data-testid="edit-target">{currentPublication?.canvas?.workObject
    ? `${currentPublication.canvas.workObject.kind}:${currentPublication.canvas.workObject.id}` : "none"}</output>;
}

function renderPlan() {
  return render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${worldId}`}>
      <AgentInteractionProvider>
        <SurfaceContextProvider>
          <PeekRegionProvider>
            <PlanSurfacePage />
            <PublicationWitness />
          </PeekRegionProvider>
        </SurfaceContextProvider>
      </AgentInteractionProvider>
    </SelectedWorldProvider>,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  currentPublication = null;
  window.history.replaceState({}, "", "/");
});

it("routes World Adventure title and Save through the visible toolbar at 390×844", async () => {
  Object.defineProperty(window, "innerWidth", { configurable: true, value: 390 });
  Object.defineProperty(window, "innerHeight", { configurable: true, value: 844 });
  window.history.replaceState({}, "", `/plan?world=${worldId}`);
  const draftKey = `dmb:world-plan-local-draft:v2:${worldId}`;
  localStorage.setItem(draftKey, JSON.stringify({
    schema_version: "dmb_plan_promotion_recovery_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: null,
    title: "Plan",
    markdown: "---\ndmb_scene_ideas: [Dormant idea]\n---\n\n# Session plan\n",
    revision: null,
  }));
  vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{ schema_version: "dmb_world_container_record_v1", world_id: worldId,
      name: "Edit Host World", source_root_relpath: "corpus/edit-host-world",
      created_at: "2026-01-01T00:00:00Z" }],
  });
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
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [],
  });
  const savedRecord: WorldOwnedPlanRecordV2 = {
    schema_version: "dmb_world_owned_plan_record_v2",
    scope_mode: "world",
    document_id: "saved-edit-host-plan",
    title: "Edited title",
    campaign_id: null,
    world_id: worldId,
    target_session: null,
    kind: "plan",
    target_relpath: "out/workspace/plan/saved-edit-host-plan.md",
    status: "active",
    content_status: "committed",
    revision: 3,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
  const create = vi.spyOn(liveApi, "createWorldOwnedPlan").mockResolvedValue({...savedRecord,revision:1,content_status:"draft"});
  vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockResolvedValue({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: savedRecord.document_id,
    title: savedRecord.title,
    target_relpath: savedRecord.target_relpath!,
    target_display_path: savedRecord.target_relpath!,
    registry_revision: 2,
    file_exists: false,
    writer_ok: true,
    writer_confirm_token: "prepared-edit-host",
    warnings: [],
    diagnostics: [],
  });
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockResolvedValue({
    schema_version: "dmb_tiptap_markdown_write_commit_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: savedRecord.document_id,
    title: savedRecord.title,
    target_relpath: savedRecord.target_relpath!,
    target_display_path: savedRecord.target_relpath!,
    registry_revision: 3,
    committed_revision: 3,
    committed_record: savedRecord,
    normalized_content_sha256: "a".repeat(64),
    writer_ok: true,
    writer_phase: "commit",
    diagnostics: [],
  });
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record: savedRecord,
    markdown: "# Session plan\n",
    content_sha256: "a".repeat(64),
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: 3,
  });

  const structureActions = vi.spyOn(authoring, "planStructureActions");
  const sceneCue = vi.spyOn(authoring, "canInsertAfterSceneCue");
  renderPlan();
  const navbar = await screen.findByRole("group", { name: "Adventure document actions" });
  await waitFor(() => expect(within(navbar).getByRole("button", { name: "Save Adventure" })).toBeEnabled());
  expect(screen.queryByTestId("markdown-editor-toolbar")).not.toBeInTheDocument();
  expect(screen.queryByLabelText("Idea title")).not.toBeInTheDocument();
  const planPage = screen.getByTestId("world-owned-plan");
  expect(within(planPage).getByRole("heading", { level: 1, name: "New Adventure" })).toHaveClass("sr-only");
  expect(within(planPage).queryByText("WORLD PLAN")).not.toBeInTheDocument();
  expect(within(planPage).queryByText("Plan changes stay local until you choose Save Adventure.")).not.toBeInTheDocument();
  expect(within(screen.getByRole("group", { name: "Adventure controls" })).getByText("Unsaved changes")).toBeInTheDocument();
  expect(screen.getByLabelText("Adventure document")).toBeInTheDocument();
  expect(screen.getByTestId("plan-authoring-identity")).toHaveTextContent("Unsaved Adventure draft");
  const localId = JSON.parse(localStorage.getItem(draftKey) ?? "null").local_draft_id;
  await waitFor(() => expect(screen.getByTestId("edit-target")).toHaveTextContent(`plan-local-draft:${localId}`));
  expect(within(navbar).getByLabelText("Adventure title")).toHaveValue("Plan");
  const indexDocument = vi.spyOn(playable, "indexPlayableStructureV2");
  const title = within(navbar).getByLabelText("Adventure title");
  const editor = (screen.getByTestId("world-owned-plan-markdown-editor")
    .querySelector(".ProseMirror") as HTMLElement & { editor: Editor }).editor;
  const serialize = vi.spyOn(editor, "getJSON");
  const scans = vi.spyOn(markdownSafety, "semanticMarkdownSerializationDiagnostics");
  for (const value of ["E", "Ed", "Edi", "Edit", "Edited title"]) {
    fireEvent.change(title, { target: { value } });
    expect(title).toHaveValue(value);
  }
  expect(scans).toHaveBeenCalledTimes(1);
  expect(serialize).toHaveBeenCalledTimes(1);
  expect(JSON.parse(localStorage.getItem(draftKey) ?? "null").title).toBe("Edited title");
  expect(indexDocument).not.toHaveBeenCalled();
  expect([structureActions.mock.calls.length, sceneCue.mock.calls.length]).toEqual([0, 0]);
  expect(screen.queryByRole("button", { name: "Edit Markdown source" })).not.toBeInTheDocument();
  for (const label of ["Page layout", "Playable structure", "Text", "Insert blocks"]) {
    expect(screen.queryByText(label, { selector: "summary" })).not.toBeInTheDocument();
  }
  for (const name of ["Bold", "Read aloud", "Insert roll table", "Add Beat"]) {
    expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
  }
  // An editor replacement can precede a Markdown update. Recheck even when the text is identical.
  const original = editor.state.doc;
  act(() => { editor.commands.setContent(original.toJSON(), false); });
  expect(editor.state.doc).not.toBe(original);
  scans.mockClear().mockReturnValueOnce([{ level: "warning", message: "Unsafe body" }]);
  fireEvent.change(title, { target: { value: "Rejected" } });
  expect(scans).toHaveBeenCalledOnce();
  expect(title).toHaveValue("Edited title");
  expect(JSON.parse(localStorage.getItem(draftKey)!).title).toBe("Edited title");
  fireEvent.change(title, { target: { value: "Edited" } });
  fireEvent.change(title, { target: { value: "Edited title" } });
  expect(scans).toHaveBeenCalledTimes(2);
  scans.mockClear();
  fireEvent.click(within(navbar).getByRole("button", { name: "Save Adventure" }));
  expect(scans).toHaveBeenCalled();
  await screen.findByText("Saved to this World.");
  expect(screen.getByRole("heading", { level: 1, name: "Edited title" })).toHaveClass("sr-only");
  expect(screen.getByTestId("plan-authoring-identity")).toHaveTextContent("Adventure editor");
  expect(screen.getByTestId("plan-authoring-identity")).not.toHaveTextContent("Edited title");
  expect(create).toHaveBeenCalledWith(expect.objectContaining({ world_id: worldId, title: "Edited title" }));
  expect(commit).toHaveBeenCalledWith(expect.objectContaining({ world_id: worldId, document_id: savedRecord.document_id }));
  await waitFor(() => expect(screen.getByTestId("edit-target")).toHaveTextContent(`document:${savedRecord.document_id}`));
  expect(commit).toHaveBeenCalledTimes(1);
  expect(commit.mock.calls[0]?.[0].markdown).toContain("dmb_scene_ideas: [Dormant idea]");
  expect(screen.queryByRole("button", { name: "Show scene: Dormant idea" })).not.toBeInTheDocument();
});
