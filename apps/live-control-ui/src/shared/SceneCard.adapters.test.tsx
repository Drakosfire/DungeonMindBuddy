import { render as rtlRender, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState, type ReactElement } from "react";
import { SurfaceContextHost, SurfaceContextProvider } from "../surfaceInteraction/contextHost";

import { afterEach, expect, it, vi } from "vitest";

import * as liveApi from "../api/liveApi";
import type { PlayRunReferenceManifestV2, WorldPlayRunRecordV2 } from "../api/types";
import { WorldPlanCardProjection } from "../planSurface/components/WorldPlanCardProjection";
import { PlayCurrentMomentCockpit } from "../playSurface/currentMoment/PlayCurrentMomentCockpit";
import { admitNativeRunbook, overlayRuntimeOnV2Ready } from "../playSurface/runbook/nativeRunbookProjection";
import type { RunbookMutationStatus } from "../playSurface/currentMoment/playRunMutation";
import { markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";

function render(ui: ReactElement) {
  return rtlRender(ui, { wrapper: ({ children }) => <SurfaceContextProvider><SurfaceContextHost />{children}</SurfaceContextProvider> });
}
vi.mock("../api/liveApi", async (importOriginal) => ({
  ...await importOriginal<typeof import("../api/liveApi")>(),
  putWorldPlayRunProgress: vi.fn(),
  getWorldPlayRun: vi.fn(),
}));

const fixtureNames = ["Conks", "Sheep", "Session29"] as const;
const sha = "a".repeat(64);
const runId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const documentId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";

function fixture(name: typeof fixtureNames[number]) {
  const longTitle = name === "Sheep" ? `The ${"very long winding corridor ".repeat(8)}of Sheep` : `${name} opening`;
  const markdown = [
    "<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->",
    `## ${name} beat`,
    "The party must choose a path.",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:one -->",
    `### ${longTitle}`,
    `${name} authored opening body.`,
    "<!-- dmb-playable-element:v2 kind=choice id=choice:one scene=scene:one -->",
    `### ${name} opening decision?`,
    `${name} choice framing.`,
    "<!-- dmb-playable-element:v2 kind=option id=option:go -->",
    "- Go ahead",
    "",
    "  Enter the next chamber.",
    "<!-- dmb-playable-element:v2 kind=option id=option:stay -->",
    "- Stay here",
    "",
    "  Wait by the door.",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:two -->",
    `### ${name} second scene`,
    `${name} authored second body.`,
    "<!-- dmb-playable-element:v2 kind=choice id=choice:two scene=scene:two -->",
    `### ${name} second decision?`,
    `${name} second framing.`,
    "<!-- dmb-playable-element:v2 kind=option id=option:leave -->",
    "- Leave now",
    "",
    "  Walk out.",
  ].join("\n") + "\n";
  const run: WorldPlayRunRecordV2 = {
    schema_version: "dmb_world_play_run_record_v2", run_id: runId, world_id: "fixture-world",
    playable_artifact_id: documentId, playable_revision: 9,
    playable_work_revision_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    playable_content_sha256: sha, run_revision: 4,
    created_at: "2026-09-30T00:00:00Z", updated_at: "2026-09-30T00:00:00Z",
    progress: { current_beat_id: "beat:one", current_scene_id: "scene:one",
      resolved_beat_ids: ["beat:one"], selections: { "choice:one": "option:go" },
      notes_by_element_id: { "scene:one": "Opening note", "scene:two": "Second scene note" } },
  };
  const manifest: PlayRunReferenceManifestV2 = {
    schema_version: "dmb_play_run_reference_manifest_v2", run_id: runId,
    playable_artifact_id: documentId, playable_revision: 9, playable_content_sha256: sha,
    sealed_at: run.created_at, beats: [{ beat_id: "beat:one", beat_kind: "spine" }],
    scenes: [{ scene_id: "scene:one", beat_id: "beat:one" }, { scene_id: "scene:two", beat_id: "beat:one" }],
    choices: [{ choice_id: "choice:one", beat_id: "beat:one", scene_id: "scene:one" },
      { choice_id: "choice:two", beat_id: "beat:one", scene_id: "scene:two" }],
    options: [{ option_id: "option:go", choice_id: "choice:one" },
      { option_id: "option:stay", choice_id: "choice:one" },
      { option_id: "option:leave", choice_id: "choice:two" }], edges: [],
  };
  return { name, longTitle, markdown, run, manifest };
}

function PlayFixture({ data }: { data: ReturnType<typeof fixture> }) {
  const [deck, setDeck] = useState(() => {
    const admitted = admitNativeRunbook({ run: data.run, manifest: data.manifest, committed: {
      schema_version: "dmb_workspace_committed_revision_v2", scope_mode: "world", world_id: data.run.world_id,
      document_id: documentId, kind: "runbook", campaign_id: null, title: data.name,
      status: "active", object_revision: 9, work_revision_id: data.run.playable_work_revision_id,
      revision_n: 9, markdown: data.markdown, content_sha256: sha,
      has_divergent_working_copy: false, target_relpath: null,
    } });
    if (admitted.status !== "ready" || admitted.grammar !== "v2") throw new Error(`Fixture not ready: ${admitted.status}`);
    return admitted;
  });
  const [mutationStatus, setMutationStatus] = useState<RunbookMutationStatus>("idle");
  return <PlayCurrentMomentCockpit deck={deck} mutationStatus={mutationStatus}
    onMutationStatus={setMutationStatus}
    onAuthoritativeRun={(run) => setDeck((current) => overlayRuntimeOnV2Ready(current, run) ?? current)} />;
}

afterEach(() => { vi.clearAllMocks(); });

it.each(fixtureNames)("shows the %s Scene and its Choices through Plan focus and Play current/inspection", async (name) => {
  const data = fixture(name);
  const imported = markdownToTiptapDoc(data.markdown);
  expect(imported.diagnostics).toEqual([]);
  const plan = render(<div style={{ width: 320 }}><WorldPlanCardProjection
    worldId={data.run.world_id} documentId={documentId} document={imported.doc}
    markdown={data.markdown} sourceWarnings={[]} basis={{ status: "verified", revision: 9, contentSha256: sha }}
    isDirty={false} sceneId="scene:one" onReturnToDocument={() => {}} /></div>);
  const user = userEvent.setup();
  const planCard = screen.getByTestId("world-plan-scene-reader").querySelector<HTMLElement>("[data-scene-card]");
  expect(planCard).toHaveAttribute("data-scene-id", "scene:one");
  expect(planCard).toHaveAttribute("data-content-sha256", sha);
  expect(within(planCard!).queryByTestId("scene-card-source-cue")).toBeNull();
  expect(planCard).toHaveAttribute("aria-labelledby", "world-plan-focused-scene-heading");
  expect(document.getElementById("world-plan-focused-scene-heading")).toHaveTextContent(data.longTitle);
  expect(planCard).toHaveTextContent(data.longTitle);
  expect(planCard).toHaveTextContent(`${name} authored opening body.`);
  expect(planCard).toHaveTextContent(`${name} opening decision?`);
  expect(planCard).toHaveTextContent("Go ahead");
  plan.rerender(<div style={{ width: 320 }}><WorldPlanCardProjection
    worldId={data.run.world_id} documentId={documentId} document={imported.doc}
    markdown={data.markdown} sourceWarnings={[]} basis={{ status: "verified", revision: 9, contentSha256: sha }}
    isDirty sceneId="scene:one" onReturnToDocument={() => {}} /></div>);
  const draftCard = screen.getByTestId("world-plan-scene-reader").querySelector<HTMLElement>("[data-scene-card]");
  expect(draftCard).toHaveAttribute("data-source-state", "draft");
  expect(draftCard).toHaveAttribute("data-source-revision", "");
  expect(draftCard).toHaveAttribute("data-content-sha256", "");
  expect(within(draftCard!).queryByTestId("scene-card-source-cue")).toBeNull();
  plan.unmount();

  render(<div style={{ width: 320 }}><PlayFixture data={data} /></div>);
  const current = screen.getByTestId("play-workspace-current");
  const currentCard = current.querySelector<HTMLElement>("[data-scene-card]");
  expect(currentCard).toHaveAttribute("data-scene-id", "scene:one");
  expect(currentCard).toHaveAttribute("data-work-revision-id", data.run.playable_work_revision_id);
  expect(within(currentCard!).getByTestId("scene-card-source-cue")).toHaveTextContent("Run-pinned Playable");
  for (const text of [data.longTitle, `${name} authored opening body.`, `${name} opening decision?`, "Go ahead"]) {
    expect(currentCard).toHaveTextContent(text);
  }
  expect(within(current).getByRole("radio", { name: /Go ahead/ })).toBeChecked();
  const currentPreview = current.querySelector<HTMLElement>('[data-option-id="option:stay"] details');
  expect(currentPreview).toHaveTextContent("Wait by the door.");
  expect(currentPreview).not.toHaveAttribute("open");
  await user.click(within(currentPreview!).getByText("Read option details"));
  expect(currentPreview).toHaveAttribute("open");
  const selectedPreview = current.querySelector<HTMLElement>('[data-option-id="option:go"] details');
  expect(selectedPreview).toHaveTextContent("Enter the next chamber.");
  expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();

  await user.click(screen.getByRole("button", { name: `Show scene: ${data.name} second scene` }));
  const inspected = screen.getByTestId("play-workspace-inspect");
  expect(inspected.querySelector("[data-scene-card]")).toHaveAttribute("data-scene-id", "scene:two");
  expect(inspected).toHaveTextContent(`${name} second decision?`);
  expect(inspected).toHaveTextContent("Leave now");
  expect(screen.getByRole("button", { name: new RegExp(`Notes.*current scene.*${data.longTitle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`) })).toBeInTheDocument();
  const inspectedPreview = inspected.querySelector<HTMLElement>('[data-option-id="option:leave"] details');
  expect(inspectedPreview).toHaveTextContent("Walk out.");
  await user.click(within(inspectedPreview!).getByText("Read option details"));
  expect(inspectedPreview).toHaveAttribute("open");
  expect(within(inspected).queryByRole("textbox")).not.toBeInTheDocument();
  expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
});

it("keeps Session29 inspection read-only until Make Current sends the exact Run CAS", async () => {
  const data = fixture("Session29");
  vi.mocked(liveApi.putWorldPlayRunProgress).mockResolvedValue({
    ...data.run, run_revision: 5,
    progress: { ...data.run.progress, current_scene_id: "scene:two" },
  });
  const user = userEvent.setup();
  render(<PlayFixture data={data} />);
  await user.click(screen.getByRole("button", { name: `Show scene: ${data.name} second scene` }));
  expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
  await user.click(screen.getByTestId("play-make-current"));
  await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));
  expect(vi.mocked(liveApi.putWorldPlayRunProgress).mock.calls[0]).toEqual([runId, data.run.world_id, {
    expected_run_revision: 4,
    progress: { ...data.run.progress, current_beat_id: "beat:one", current_scene_id: "scene:two" },
  }]);
});

it("rolls in independently disclosed Plan and Play tables and restores the Play result", async () => {
  const data = fixture("Conks");
  const table = (id: string, title: string, outcome: string) => [
    "```dmb-roll-table-v1",
    JSON.stringify({schema_version:"dmb_roll_table_v1",table_id:`table:${id}`,title,die_sides:4,
      rows:[{row_id:"row:result",min:1,max:4,outcome}]}),
    "```",
  ].join("\n");
  data.markdown = data.markdown.replace("Conks authored opening body.",
    ["Conks authored opening body.", table("houses","Houses lost","One house"), table("weather","Weather","Still air")].join("\n\n")+"\n");
  const imported = markdownToTiptapDoc(data.markdown);
  expect(imported.diagnostics).toEqual([]);
  const user = userEvent.setup();
  async function checkDisclosure() {
    const houses = screen.getByText("Houses lost · d4");
    const weather = screen.getByText("Weather · d4");
    expect(houses.closest("details")).not.toHaveAttribute("open");
    expect(weather.closest("details")).not.toHaveAttribute("open");
    await user.click(houses);
    expect(houses.closest("details")).toHaveAttribute("open");
    expect(within(houses.closest("details")!).getByText("One house")).toBeInTheDocument();
    expect(weather.closest("details")).not.toHaveAttribute("open");
    const table = houses.closest("details")!;
    await user.click(within(table).getByRole("button", { name: "Roll d4" }));
    expect(within(table).getByRole("status")).toHaveTextContent(/Rolled [1-4] · One house/);
    expect(within(table).getByText("One house").closest("tr")).toHaveAttribute("data-roll-result");
    await user.click(weather);
    await user.click(houses);
    expect(houses.closest("details")).not.toHaveAttribute("open");
    expect(weather.closest("details")).toHaveAttribute("open");
    await user.click(houses);
    expect(within(table).getByRole("status")).toHaveTextContent("One house");
    expect(within(weather.closest("details")!).getByRole("status")).toBeEmptyDOMElement();
    expect(screen.queryByText(/edit in Markdown/i)).not.toBeInTheDocument();
  }
  const plan = render(<WorldPlanCardProjection worldId={data.run.world_id} documentId={documentId}
    document={imported.doc} markdown={data.markdown} sourceWarnings={[]}
    basis={{status:"verified",revision:9,contentSha256:sha}} isDirty={false} sceneId="scene:one" onReturnToDocument={() => {}} />);
  await checkDisclosure();
  plan.unmount();
  const play = render(<PlayFixture data={data} />);
  await checkDisclosure();
  const result = within(screen.getByText("Houses lost · d4").closest("details")!).getByRole("status").textContent;
  play.unmount();
  const reopened = render(<PlayFixture data={data} />);
  await user.click(screen.getByText("Houses lost · d4"));
  expect(within(screen.getByText("Houses lost · d4").closest("details")!).getByRole("status")).toHaveTextContent(result!);
  reopened.unmount();
  const otherRun = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
  render(<PlayFixture data={{ ...data, run: { ...data.run, run_id: otherRun },
    manifest: { ...data.manifest, run_id: otherRun } }} />);
  await user.click(screen.getByText("Houses lost · d4"));
  expect(within(screen.getByText("Houses lost · d4").closest("details")!).getByRole("status")).toBeEmptyDOMElement();
  sessionStorage.clear();
  expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
});

it("retains inspected scene and original provenance across effective edition metadata changes", async () => {
  const data = fixture("Session29");
  const admission = admitNativeRunbook({ run: data.run, manifest: data.manifest, committed: {
    schema_version: "dmb_workspace_committed_revision_v2", scope_mode: "world", world_id: data.run.world_id,
    document_id: documentId, kind: "plan", campaign_id: null, title: data.name, status: "active", object_revision: 9,
    work_revision_id: data.run.playable_work_revision_id, revision_n: 9, markdown: data.markdown,
    content_sha256: sha, has_divergent_working_copy: false, target_relpath: null,
  } });
  if (admission.status !== "ready" || admission.grammar !== "v2") throw new Error("expected fixture");
  const edition = { schema_version: "dmb_world_play_run_content_v1" as const, world_id: data.run.world_id, run_id: runId,
    origin: { playable_artifact_id: documentId, playable_revision: 9, playable_work_revision_id: data.run.playable_work_revision_id, playable_content_sha256: sha },
    source: "edition" as const, edition_revision: 1, edition_revision_id: "dddddddd-dddd-4ddd-8ddd-dddddddddddd", markdown: data.markdown,
    content_sha256: "b".repeat(64), committed_at: "2026-10-18T00:00:00Z", observed_run_revision: 4, structure_sha256: sha };
  const view = render(<PlayCurrentMomentCockpit deck={{ ...admission, effectiveContent: edition }} mutationStatus="idle" onMutationStatus={() => {}} onAuthoritativeRun={() => {}} />);
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "Show scene: Session29 second scene" }));
  expect(screen.getByTestId("play-make-current")).toBeInTheDocument();
  view.rerender(<PlayCurrentMomentCockpit deck={{ ...admission, effectiveContent: { ...edition, edition_revision: 2, content_sha256: "c".repeat(64) } }} mutationStatus="idle" onMutationStatus={() => {}} onAuthoritativeRun={() => {}} />);
  expect(screen.getByTestId("play-make-current")).toBeInTheDocument();
  const card = document.querySelector('[data-scene-card="true"][data-scene-id="scene:two"]');
  expect(card).toHaveAttribute("data-edition-revision", "2");
  expect(card).toHaveAttribute("data-work-revision-id", data.run.playable_work_revision_id);
  expect(card).toHaveAttribute("data-content-sha256", sha);
  expect(card).toHaveAttribute("data-effective-content-sha256", "c".repeat(64));
  expect(screen.getByTestId("scene-card-source-cue")).toHaveTextContent("Session copy · revision 2 · From Plan version 9");
});
