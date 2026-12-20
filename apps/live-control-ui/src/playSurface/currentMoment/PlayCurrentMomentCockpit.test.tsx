import { readFileSync } from "node:fs";
import { URL as NodeURL } from "node:url";
import * as contextReferences from "../../worldContext/worldContextReferences";
import * as contextMedia from "../../worldContext/worldContextMedia";
import { fireEvent, render as rtlRender, screen, waitFor, within, type RenderOptions } from "@testing-library/react";
import type { ReactElement } from "react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as liveApi from "../../api/liveApi";
import { LiveApiError } from "../../api/liveApi";
import type {
  PlayRunProgress,
  PlayRunRecord,
  PlayRunReferenceManifestV2,
  WorldPlayRunRecordV2,
} from "../../api/types";
import { admitNativeRunbook, overlayRuntimeOnV2Ready } from "../runbook/nativeRunbookProjection";
import type { RunbookMutationStatus } from "./playRunMutation";
import { PlayRecordedOutcomes, PlaySceneOutline } from "./PlayCockpitPanels";
import { PlayCurrentMomentCockpit } from "./PlayCurrentMomentCockpit";
import { SurfaceContextHost, SurfaceContextProvider } from "../../surfaceInteraction/contextHost";
import { BREACH_DOGFOOD_RUNBOOK_MARKDOWN, breachDogfoodManifestV2 } from "../../test/breachDogfoodFixture";

// Read retained source/context through the same More action used by the UI.
function playDetails(testId: string) {
  if (!screen.queryByTestId(testId)) {
    const more = screen.getByRole("button", { name: "More Play controls" });
    if (more.getAttribute("aria-expanded") === "false") fireEvent.click(more);
  }
  return screen.getByTestId(testId);
}

function render(ui: ReactElement, options?: Omit<RenderOptions, "wrapper">) {
  return rtlRender(ui, { ...options, wrapper: ({ children }) => <SurfaceContextProvider><SurfaceContextHost />{children}</SurfaceContextProvider> });
}

// Existing writer cases exercise the now-collapsed control through its public toggle.
function sceneNoteField() {
  const toggle = screen.getByRole("button", { name: /^Notes ·/ });
  if (toggle.getAttribute("aria-expanded") === "false") fireEvent.click(toggle);
  return screen.getByLabelText("Scene note");
}

function openRunRecord() {
  const more = screen.getByRole("button", { name: "More Play controls" });
  if (more.getAttribute("aria-expanded") === "false") fireEvent.click(more);
  fireEvent.click(screen.getByRole("button", { name: "Run record" }));
}

const RUN_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const OTHER_RUN_ID = "cccccccc-cccc-4ccc-8ccc-cccccccccccc";
const ARTIFACT_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
const CONTENT_SHA = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";

const MARKDOWN = [
  "<!-- dmb-playable-element:v2 kind=beat id=beat:survive beat_kind=spine -->",
  "## Survive the Current Breach",
  "",
  "Hold the mire until the wall is sealed.",
  "",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:tunnel -->",
  "### Tunnel Breach",
  "",
  "Tunnel unique body.",
  "",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:north-gate -->",
  "### North Gate",
  "",
  "North Gate unique body.",
  "",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:courtyard -->",
  "### Courtyard",
  "",
  "Courtyard unique body.",
  "",
].join("\n");

const EMPTY_BEAT_MARKDOWN = [
  "<!-- dmb-playable-element:v2 kind=beat id=beat:survive beat_kind=spine -->",
  "## Survive the Current Breach",
  "",
  "Hold the mire until the wall is sealed.",
  "",
].join("\n");

vi.mock("../../api/liveApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/liveApi")>();
  return {
    ...actual,
    putPlayRunProgress: vi.fn(),
    getPlayRun: vi.fn(),
    putWorldPlayRunProgress: vi.fn(),
    getWorldPlayRun: vi.fn(),
  };
});

function progress(overrides: Partial<PlayRunProgress> = {}): PlayRunProgress {
  return {
    current_scene_id: null,
    current_beat_id: "beat:survive",
    resolved_beat_ids: [],
    selections: {},
    notes_by_element_id: {},
    ...overrides,
  };
}

function runRecord(overrides: Partial<PlayRunRecord> = {}): PlayRunRecord {
  return {
    schema_version: "dmb_play_run_record_v1",
    run_id: RUN_ID,
    campaign_id: "longmont-c2",
    playable_artifact_id: ARTIFACT_ID,
    playable_revision: 3,
    playable_content_sha256: CONTENT_SHA,
    run_revision: 4,
    created_at: "2026-08-17T00:00:00Z",
    updated_at: "2026-08-17T00:00:00Z",
    progress: progress(),
    ...overrides,
  };
}

function worldRunRecord(overrides: Partial<WorldPlayRunRecordV2> = {}): WorldPlayRunRecordV2 {
  return {
    schema_version: "dmb_world_play_run_record_v2",
    run_id: RUN_ID,
    world_id: "longmont-c2",
    playable_artifact_id: ARTIFACT_ID,
    playable_revision: 3,
    playable_work_revision_id: "11111111-1111-4111-8111-111111111111",
    playable_content_sha256: CONTENT_SHA,
    run_revision: 4,
    created_at: "2026-09-30T00:00:00Z",
    updated_at: "2026-09-30T00:00:00Z",
    progress: progress(),
    ...overrides,
  };
}

function currentWorldRun(progressOverrides: Partial<PlayRunProgress> = {}): WorldPlayRunRecordV2 {
  return worldRunRecord({
    progress: progress({ current_scene_id: "scene:north-gate", ...progressOverrides }),
  });
}

function storedSceneNoteCache(): { key: string; value: Record<string, unknown> } | null {
  const key = Object.keys(localStorage).find((candidate) => candidate.startsWith("dmb.play.scene-note-draft.v1:"));
  if (!key) return null;
  const raw = localStorage.getItem(key);
  if (!raw) return null;
  return { key, value: JSON.parse(raw) as Record<string, unknown> };
}

function v2Manifest(scenes: PlayRunReferenceManifestV2["scenes"]): PlayRunReferenceManifestV2 {
  return {
    schema_version: "dmb_play_run_reference_manifest_v2",
    run_id: RUN_ID,
    playable_artifact_id: ARTIFACT_ID,
    playable_revision: 3,
    playable_content_sha256: CONTENT_SHA,
    sealed_at: "2026-08-17T00:00:00Z",
    beats: [{ beat_id: "beat:survive", beat_kind: "spine" }],
    scenes,
    choices: [],
    options: [],
    edges: [],
  };
}

function readyDeck(run: PlayRunRecord = runRecord(), markdown: string = MARKDOWN) {
  const scenes = markdown === EMPTY_BEAT_MARKDOWN
    ? []
    : [
      { scene_id: "scene:tunnel", beat_id: "beat:survive" },
      { scene_id: "scene:north-gate", beat_id: "beat:survive" },
      { scene_id: "scene:courtyard", beat_id: "beat:survive" },
    ];
  const admitted = admitNativeRunbook({
    run: { ...run, run_id: run.run_id },
    manifest: { ...v2Manifest(scenes), run_id: run.run_id },
    committed: {
      schema_version: "dmb_workspace_committed_revision_v1",
      document_id: run.playable_artifact_id,
      kind: "runbook",
      campaign_id: "longmont-c2",
      title: "Mireward Breach",
      status: "active",
      object_revision: run.playable_revision,
      work_revision_id: "11111111-1111-4111-8111-111111111111",
      revision_n: run.playable_revision,
      markdown,
      content_sha256: run.playable_content_sha256,
      has_divergent_working_copy: false,
      target_relpath: "out/workspace/runbooks/mireward.md",
    },
  });
  if (admitted.status !== "ready") throw new Error(`expected ready, got ${admitted.status}`);
  if (admitted.grammar !== "v2") throw new Error("expected v2");
  return admitted;
}

function readyWorldDeck(run: WorldPlayRunRecordV2 = worldRunRecord(), kind: "runbook" | "plan" = "runbook", markdown = MARKDOWN) {
  const scenes = [
    { scene_id: "scene:tunnel", beat_id: "beat:survive" },
    { scene_id: "scene:north-gate", beat_id: "beat:survive" },
    { scene_id: "scene:courtyard", beat_id: "beat:survive" },
  ];
  const admitted = admitNativeRunbook({
    run,
    manifest: {
      ...v2Manifest(scenes),
      run_id: run.run_id,
      playable_artifact_id: run.playable_artifact_id,
      playable_revision: run.playable_revision,
      playable_content_sha256: run.playable_content_sha256,
    },
    committed: {
      schema_version: "dmb_workspace_committed_revision_v2",
      scope_mode: "world",
      world_id: run.world_id,
      document_id: run.playable_artifact_id,
      kind,
      campaign_id: null,
      title: "World Mireward Breach",
      status: "active",
      object_revision: run.playable_revision,
      work_revision_id: run.playable_work_revision_id,
      revision_n: run.playable_revision,
      markdown,
      content_sha256: run.playable_content_sha256,
      has_divergent_working_copy: false,
      target_relpath: null,
    },
  });
  if (admitted.status !== "ready" || admitted.grammar !== "v2") {
    throw new Error(`expected ready World v2 deck, got ${admitted.status}`);
  }
  return admitted;
}

function Harness({
  initialRun = runRecord(),
  markdown = MARKDOWN,
  onInspectedSceneChange,
}: {
  initialRun?: PlayRunRecord;
  markdown?: string;
  onInspectedSceneChange?: (sceneId: string | null) => void;
}) {
  const [deck, setDeck] = useState(() => readyDeck(initialRun, markdown));
  const [mutationStatus, setMutationStatus] = useState<RunbookMutationStatus>("idle");
  return (
    <PlayCurrentMomentCockpit
      deck={deck}
      onInspectedSceneChange={onInspectedSceneChange}
      mutationStatus={mutationStatus}
      onMutationStatus={setMutationStatus}
      onAuthoritativeRun={(run) =>
        setDeck((current) => overlayRuntimeOnV2Ready(current, run) ?? current)
      }
    />
  );
}

function WorldHarness({ initialRun = worldRunRecord(), kind }: { initialRun?: WorldPlayRunRecordV2; kind?: "runbook" | "plan" }) {
  const [deck, setDeck] = useState(() => readyWorldDeck(initialRun,kind));
  const [mutationStatus, setMutationStatus] = useState<RunbookMutationStatus>("idle");
  return (
    <PlayCurrentMomentCockpit
      deck={deck}
      mutationStatus={mutationStatus}
      onMutationStatus={setMutationStatus}
      onAuthoritativeRun={(run) =>
        setDeck((current) => overlayRuntimeOnV2Ready(current, run) ?? current)
      }
    />
  );
}

beforeEach(() => localStorage.clear());

describe("PlayCurrentMomentCockpit", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("labels an edited Runbook-origin session copy with its actual source", () => {
    const admission = readyWorldDeck(worldRunRecord({
      progress: progress({ current_scene_id: "scene:tunnel" }),
    }));
    const deck = {
      ...admission,
      effectiveContent: {
        schema_version: "dmb_world_play_run_content_v1" as const,
        world_id: admission.run.world_id,
        run_id: admission.run.run_id,
        origin: {
          playable_artifact_id: admission.run.playable_artifact_id,
          playable_revision: admission.run.playable_revision,
          playable_work_revision_id: admission.run.playable_work_revision_id,
          playable_content_sha256: admission.run.playable_content_sha256,
        },
        source: "edition" as const,
        edition_revision: 1,
        edition_revision_id: "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        markdown: MARKDOWN,
        content_sha256: "b".repeat(64),
        committed_at: "2026-10-18T00:00:00Z",
        observed_run_revision: admission.run.run_revision,
        structure_sha256: "a".repeat(64),
      },
    };
    render(<PlayCurrentMomentCockpit deck={deck} mutationStatus="idle" onMutationStatus={() => {}} onAuthoritativeRun={() => {}} />);

    expect(screen.getByTestId("scene-card-source-cue")).toHaveTextContent("Session copy · revision 1 · From Runbook version 3");
  });

  it("renders the persisted Scene as the central workspace", () => {
    render(
      <Harness
        initialRun={runRecord({
          progress: progress({ current_scene_id: "scene:tunnel" }),
        })}
      />,
    );
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel unique body.");
    expect(screen.getByRole("navigation", { name: "Contents" }).querySelector('[data-current="true"]')).toHaveTextContent("Tunnel Breach");
    expect(playDetails("play-beat-context-disclosure")).toHaveAttribute("data-beat-id", "beat:survive");
    expect(screen.queryByTestId("play-workspace-beat-only")).not.toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("keeps authored current Beat context available while a Scene is active", async () => {
    const user = userEvent.setup();
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({
            current_scene_id: "scene:north-gate",
            resolved_beat_ids: ["beat:hold-breach"],
          }),
        })}
      />,
    );
    const context = playDetails("play-beat-context-disclosure");
    expect(context).toHaveAttribute("data-beat-id", "beat:hold-breach");
    expect(context).toHaveAttribute("data-beat-resolved", "true");
    expect(context).toHaveTextContent("spine · Resolved");
    await user.click(within(context).getByText("Hold the Breach"));
    expect(context).toHaveTextContent("Creatures have broken through the defensive wall.");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("places the active Scene before supporting rails in reading and keyboard order", () => {
    render(<Harness initialRun={runRecord({
      progress: progress({ current_scene_id: "scene:north-gate" }),
    })} />);

    const scene = screen.getByTestId("play-workspace-current");
    const beatToggle = screen.getByTestId("play-beat-context-toggle");
    const glanceToggle = screen.getByTestId("play-at-a-glance-toggle");
    expect(scene.compareDocumentPosition(beatToggle) & Node.DOCUMENT_POSITION_FOLLOWING).not.toBe(0);
    expect(beatToggle.compareDocumentPosition(glanceToggle) & Node.DOCUMENT_POSITION_FOLLOWING).not.toBe(0);
  });

  it("renders a named table and following cues in its admitted Scene without sibling leakage", () => {
    const markdown = MARKDOWN.replace("Tunnel unique body.", [
      "Negotiate before initiative.", "", "## Compound tactics", "",
      "| Combatant | Conditional tactic |", "| --- | --- |",
      "| Wizard | May flee if threatened |", "| Bear | Initially in the outhouse |", "",
      "GM cue after the table.",
    ].join("\n"));
    render(<Harness markdown={markdown} initialRun={runRecord({
      progress: progress({ current_scene_id: "scene:tunnel" }),
    })} />);
    const body = screen.getByTestId("play-workspace-current").querySelector(".play-scene-board-body");
    expect(body).toHaveTextContent("Negotiate before initiative.");
    expect(body?.querySelector("h2")).toHaveTextContent("Compound tactics");
    expect(body?.querySelector("table")).toHaveTextContent("Initially in the outhouse");
    expect(body).toHaveTextContent("GM cue after the table.");
    expect(body).not.toHaveTextContent("North Gate unique body.");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("renders admitted Scene body AST with references and authored block structure", () => {
    const markdown = MARKDOWN.replace(
      "Tunnel unique body.",
      [
        "A long warehouse paragraph names [Lysandra Ironveil](dmb-node:lysandra-ironveil) and preserves its inline reference.",
        "",
        "A second paragraph remains separate.",
        "",
        "- Inspect the loading bay",
        "- Check the upper windows",
        "",
        "> Read this aloud before the guards arrive.",
      ].join("\n"),
    );
    render(
      <Harness
        markdown={markdown}
        initialRun={runRecord({ progress: progress({ current_scene_id: "scene:tunnel" }) })}
      />,
    );
    const body = screen.getByTestId("play-workspace-current").querySelector(".play-scene-board-body");
    expect(body).toBeInTheDocument();
    expect(body?.querySelectorAll(":scope > p")).toHaveLength(2);
    expect(body?.querySelectorAll(":scope > ul > li")).toHaveLength(2);
    expect(body?.querySelector(":scope > blockquote")).toHaveTextContent(
      "Read this aloud before the guards arrive.",
    );
    const reference = body?.querySelector('[data-plan-card-reference="graph"]');
    expect(reference).toHaveTextContent("Lysandra Ironveil");
    expect(reference).toHaveAttribute("data-graph-node-id", "lysandra-ironveil");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("opens the saved card reference in the run World and keeps the card current when unavailable", async () => {
    HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
    HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
    const lookup = vi.spyOn(liveApi, "inspectCurrentWorldEntity").mockRejectedValueOnce(new Error("Reviewed object is unavailable."));
    const run = currentWorldRun({ current_scene_id: "scene:tunnel" });
    const markdown = MARKDOWN.replace("Tunnel unique body.", "[Lysandra](#dmb-ref:graph-node:ent:lysandra)");
    render(<PlayCurrentMomentCockpit deck={readyWorldDeck(run, "plan", markdown)}
      mutationStatus="idle" onMutationStatus={vi.fn()} onAuthoritativeRun={vi.fn()} />);
    const card = screen.getByTestId("play-workspace-current");
    const reference = within(card).getByRole("button", { name: "Lysandra" });
    fireEvent.click(reference);
    const inspector = screen.getByRole("dialog", { name: "World Graph object" });
    expect(await within(inspector).findByRole("alert")).toHaveTextContent("Reviewed object is unavailable.");
    expect(lookup).toHaveBeenCalledExactlyOnceWith(run.world_id, "ent:lysandra", expect.any(AbortSignal));
    fireEvent.click(within(inspector).getByRole("button", { name: "Close object" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByTestId("play-workspace-current")).toBe(card);
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
    lookup.mockRestore();
  });

  it("keeps empty Plan context discoverable beside the card", () => {
    const run = currentWorldRun({ current_scene_id: "scene:tunnel" });
    render(<PlayCurrentMomentCockpit deck={readyWorldDeck(run, "plan", MARKDOWN)}
      mutationStatus="idle" onMutationStatus={vi.fn()} onAuthoritativeRun={vi.fn()} />);
    const card = screen.getByTestId("play-workspace-current");
    expect(card).toHaveTextContent("Tunnel unique body.");
    const panel = within(card).getByRole("complementary", { name: "Plan context" });
    expect(panel.closest(".play-context-rail")).not.toBeNull();
    expect(panel.closest(".surface-card-layout")).toBeNull();
    expect(panel).toHaveTextContent("No World references yet.");
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
  });

  it("reuses scene context on rerender and refreshes the party when the deck changes", async () => {
    const run = currentWorldRun({ current_scene_id: "scene:tunnel" });
    const makeDeck = (name: string, markdown = MARKDOWN) => readyWorldDeck(run, "plan", markdown.replace(
      "North Gate unique body.", `Present: [${name}](#dmb-ref:graph-node:ent:guard)`));
    const first = makeDeck("Lysandra", MARKDOWN.replace("Tunnel unique body.",
      "[Read the source](#dmb-ref:citation:pdf_00000000-0000-4000-8000-000000000001_0)"));
    const props = { mutationStatus: "idle" as const, onMutationStatus: vi.fn(), onAuthoritativeRun: vi.fn() };
    const scan = vi.spyOn(contextReferences, "worldContextReferences");
    const media = vi.spyOn(contextMedia, "worldContextMaterial");
    const view = render(<PlayCurrentMomentCockpit deck={first} {...props} />);
    fireEvent.click(screen.getByText("Party locations"));
    fireEvent.click(screen.getByText("Lysandra", { selector: "summary strong" }));
    expect(await screen.findByLabelText("Move Lysandra")).toBeVisible();
    expect(screen.getByText("Source passages")).toBeVisible();
    const body = first.beats.flatMap(beat => beat.scenes).find(scene => scene.id === "scene:tunnel")!.bodyContent;
    expect(media.mock.calls.filter(([content]) => content === body)).toHaveLength(1);
    scan.mockClear();
    media.mockClear();
    view.rerender(<PlayCurrentMomentCockpit deck={first} {...props} />);
    expect([scan.mock.calls.length, media.mock.calls.length]).toEqual([0, 0]);
    view.rerender(<PlayCurrentMomentCockpit deck={makeDeck("Brin")} {...props} />);
    expect(screen.queryByLabelText("Move Lysandra")).toBeNull();
    expect(screen.queryByText("Source passages")).toBeNull();
    expect(screen.getByLabelText("Move Brin")).toBeInTheDocument();
  });

  it("keeps context in a separate rail for both live and inspected scenes", () => {
    const run = currentWorldRun({ current_scene_id: "scene:tunnel" });
    const markdown = "Location: [Edge](#dmb-ref:graph-node:loc:edge)\n\n" +
      MARKDOWN
        .replace("Tunnel unique body.", "Present: [Lysandra](#dmb-ref:graph-node:ent:lysandra)\n\n"
          + "Ask [Brin](#dmb-ref:graph-node:ent:brin) about the gate.")
        .replace("North Gate unique body.", "Location: [Gate](#dmb-ref:graph-node:loc:gate)");
    render(<PlayCurrentMomentCockpit deck={readyWorldDeck(run, "plan", markdown)}
      mutationStatus="idle" onMutationStatus={vi.fn()} onAuthoritativeRun={vi.fn()} />);
    const card = screen.getByTestId("play-workspace-current");
    const rail = card.querySelector(".play-context-rail") as HTMLElement;
    const paper = card.querySelector(".surface-card-layout") as HTMLElement;
    expect(rail.parentElement).toBe(paper.parentElement);
    const plan = within(rail).getByRole("complementary", { name: "Plan context" });
    const scene = within(rail).getByRole("complementary", { name: "Scene context" });
    expect(within(plan).getByRole("button", { name: "Open Edge in the World viewer" })).toBeVisible();
    expect(within(scene).getByRole("button", { name: "Open Lysandra in the World viewer" })).toBeVisible();
    expect(within(paper).getByRole("button", { name: "Brin", exact: true })).toBeVisible();
    expect(paper).not.toHaveTextContent("Lysandra");
    expect(screen.getByRole("button", { name: "Show scene: Tunnel Breach" })).toHaveTextContent("Ask Brin about the gate.");
    expect(screen.getByRole("button", { name: "Show scene: Tunnel Breach" })).not.toHaveTextContent("Lysandra");

    expect(screen.queryByRole("button", { name: "Context", exact: true })).not.toBeInTheDocument();
    expect(rail).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Show scene: North Gate" }));
    const inspected = screen.getByTestId("play-workspace-inspect");
    expect(inspected.querySelector(".play-context-rail")).toBeVisible();
    expect(within(inspected).getByRole("button", { name: "Open Gate in the World viewer" })).toBeVisible();
    expect(inspected.querySelector(".surface-card-layout")).not.toHaveTextContent("Location: Gate");
    expect(within(inspected).getByRole("button", { name: "Make North Gate current" })).toBeVisible();
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
  });

  it("fails closed for unsafe or unknown captured body nodes and keeps legacy plain text readable", () => {
    const unsafeDeck = readyDeck(runRecord({
      progress: progress({ current_scene_id: "scene:tunnel" }),
    }));
    const scene = unsafeDeck.beats[0]?.scenes.find((entry) => entry.id === "scene:tunnel");
    if (!scene) throw new Error("expected fixture Scene");
    scene.bodyContent = [{
      type: "paragraph",
      content: [{
        type: "text",
        text: "unsafe link",
        marks: [{ type: "link", attrs: { href: "javascript:alert(1)" } }],
      }],
    }];
    scene.bodyText = "must not fall back when captured content is unsafe";
    const renderDeck = (deck: ReturnType<typeof readyDeck>) => (
      <PlayCurrentMomentCockpit
        deck={deck}
        mutationStatus="idle"
        onMutationStatus={() => undefined}
        onAuthoritativeRun={() => undefined}
      />
    );
    const { rerender } = render(renderDeck(unsafeDeck));
    expect(screen.getByRole("status")).toHaveTextContent("cannot be displayed safely");
    expect(screen.queryByText("must not fall back when captured content is unsafe")).not.toBeInTheDocument();

    const unknownDeck = readyDeck(runRecord({
      progress: progress({ current_scene_id: "scene:tunnel" }),
    }));
    const unknownScene = unknownDeck.beats[0]?.scenes.find((entry) => entry.id === "scene:tunnel");
    if (!unknownScene) throw new Error("expected fixture Scene");
    unknownScene.bodyContent = [{ type: "paragraph", content: [{ type: "unregisteredAuthoredNode", text: "unknown" }] }];
    rerender(renderDeck(unknownDeck));
    expect(screen.getByRole("status")).toHaveTextContent("cannot be displayed safely");
    expect(screen.queryByText("unknown")).not.toBeInTheDocument();

    unknownScene.bodyContent = [{
      type: "paragraph",
      content: [{ type: "text", text: "unknown mark", marks: [{ type: "unregisteredMark" }] }],
    }];
    rerender(renderDeck(unknownDeck));
    expect(screen.getByRole("status")).toHaveTextContent("cannot be displayed safely");
    expect(screen.queryByText("unknown mark")).not.toBeInTheDocument();

    const legacyDeck = readyDeck(runRecord({
      progress: progress({ current_scene_id: "scene:tunnel" }),
    }));
    const legacyScene = legacyDeck.beats[0]?.scenes.find((entry) => entry.id === "scene:tunnel");
    if (!legacyScene) throw new Error("expected fixture Scene");
    delete legacyScene.bodyContent;
    legacyScene.bodyText = "Legacy plain body remains readable.";
    rerender(renderDeck(legacyDeck));
    expect(within(screen.getByTestId("play-central-workspace")).getByText("Legacy plain body remains readable.")).toBeInTheDocument();
  });

  it("does not fabricate a Scene when none is current", () => {
    render(<Harness />);
    expect(screen.getByTestId("play-workspace-beat-only")).toBeInTheDocument();
    expect(screen.getByTestId("play-current-scene")).toHaveTextContent("No Scene is current");
    expect(screen.queryByTestId("play-workspace-current")).not.toBeInTheDocument();
    expect(within(screen.getByTestId("play-central-workspace")).queryByText("Tunnel unique body.")).not.toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("collapses Beat Context without writing progress", async () => {
    const user = userEvent.setup();
    render(
      <Harness
        initialRun={runRecord({
          progress: progress({ current_scene_id: "scene:tunnel" }),
        })}
      />,
    );
    const toggle = screen.getByTestId("play-beat-context-toggle");
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-beat-collapsed", "true");
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-glance-collapsed", "true");
    expect(screen.getByTestId("play-beat-context")).toHaveClass("is-collapsed");
    expect(screen.queryByTestId("play-beat-context-title")).not.toBeInTheDocument();
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel unique body.");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("collapses Recorded outcomes without writing progress", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-glance-collapsed", "true");
    await user.click(screen.getByRole("button", { name: "More Play controls" }));
    await user.click(screen.getByRole("button", { name: "Run record" }));
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-glance-collapsed", "false");
    await user.click(screen.getByTestId("play-at-a-glance-toggle"));
    expect(screen.getByRole("button", { name: "More Play controls" })).toHaveFocus();
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-glance-collapsed", "true");
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-beat-collapsed", "false");
    expect(screen.getByTestId("play-at-a-glance")).toHaveClass("is-collapsed");
    expect(screen.queryByTestId("play-recorded-choices-empty")).not.toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("collapses both rails without occupying expanded column tracks", async () => {
    const user = userEvent.setup();
    render(
      <Harness
        initialRun={runRecord({
          progress: progress({ current_scene_id: "scene:tunnel" }),
        })}
      />,
    );
    const shell = screen.getByTestId("play-cockpit-shell");
    expect(shell).toHaveAttribute("data-beat-collapsed", "false");
    expect(shell).toHaveAttribute("data-glance-collapsed", "true");
    await user.click(screen.getByTestId("play-beat-context-toggle"));
    await user.click(screen.getByRole("button", { name: "More Play controls" }));
    await user.click(screen.getByRole("button", { name: "Run record" }));
    await user.click(screen.getByTestId("play-at-a-glance-toggle"));
    expect(shell).toHaveAttribute("data-beat-collapsed", "true");
    expect(shell).toHaveAttribute("data-glance-collapsed", "true");
    expect(screen.getByTestId("play-beat-context")).toHaveClass("is-collapsed");
    expect(screen.getByTestId("play-at-a-glance")).toHaveClass("is-collapsed");
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel unique body.");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("keeps compact panel controls reachable and opens only one panel at a time", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("ResizeObserver", undefined);
    vi.stubGlobal("matchMedia", vi.fn(() => ({
      matches: true,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })));

    render(
      <Harness
        initialRun={runRecord({
          progress: progress({ current_scene_id: "scene:tunnel" }),
        })}
      />,
    );

    const shell = screen.getByTestId("play-cockpit-shell");
    const scenes = screen.getByRole("button", { name: "Contents" });
    expect(scenes).toHaveAttribute("aria-expanded", "false");

    await user.click(scenes);
    expect(scenes).toHaveAttribute("aria-expanded", "true");
    expect(shell).toHaveAttribute("data-beat-collapsed", "false");
    expect(shell).toHaveAttribute("data-glance-collapsed", "true");

    await user.click(screen.getByRole("button", { name: "More Play controls" }));
    await user.click(screen.getByRole("button", { name: "Run record" }));
    expect(scenes).toHaveAttribute("aria-expanded", "false");
    expect(shell).toHaveAttribute("data-glance-collapsed", "false");
    expect(shell).toHaveAttribute("data-beat-collapsed", "true");
    expect(shell).toHaveAttribute("data-glance-collapsed", "false");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("keeps More navigation read-only and restores its focus", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("matchMedia", vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })));
    render(<Harness initialRun={runRecord({ progress: progress({ current_scene_id: "scene:tunnel" }) })} />);
    const more = screen.getByRole("button", { name: "More Play controls" });
    await user.click(more);
    await user.click(screen.getByRole("button", { name: "Next", exact: true }));
    expect(screen.getByTestId("play-workspace-inspect")).toHaveTextContent("North Gate");
    expect(more).toHaveAttribute("aria-expanded", "false");
    await waitFor(() => expect(more).toHaveFocus());
    await user.click(more);
    await user.click(screen.getByRole("button", { name: "Show current scene" }));
    await waitFor(() => expect(more).toHaveFocus());
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel Breach");
    await user.click(more);
    await user.click(screen.getByRole("button", { name: "Browse Contents" }));
    await waitFor(() => expect(more).toHaveFocus());
    await user.keyboard("{Escape}");
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-beat-collapsed", "true");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("preserves Worldbuilding source provenance under More", () => {
    const deck = readyWorldDeck();
    render(<PlayCurrentMomentCockpit deck={{ ...deck, snapshot: { ...deck.snapshot, kind: "worldbuilding_source" } }} campaignId="longmont-c2" onRunChange={vi.fn()} />);
    expect(playDetails("play-source-cue")).toHaveTextContent("Created from saved Worldbuilding source version 3");
  });

  it("returns focus to More when Escape closes its focused menu action", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const more = screen.getByRole("button", { name: "More Play controls" });
    await user.click(more);
    await user.tab();
    expect(screen.getByRole("button", { name: "Run record" })).toHaveFocus();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(more).toHaveFocus());
    expect(more).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("button", { name: "Run record" })).not.toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("skips closed Party destinations and reuses the inspected scene on rerender", () => {
    const run = currentWorldRun({
      current_scene_id: "scene:tunnel",
      group_scene_ids: { Exchange: "scene:tunnel", Bath: "scene:courtyard" },
    });
    const deck = readyWorldDeck(run);
    const scenes = deck.beats[0].scenes;
    const find = vi.spyOn(scenes, "find");
    const some = vi.spyOn(scenes, "some");
    const props = { deck, mutationStatus: "idle" as const, onMutationStatus: vi.fn(),
      onAuthoritativeRun: vi.fn(), initialInspectedSceneId: "scene:courtyard" };
    const view = render(<PlayCurrentMomentCockpit {...props} />);
    find.mockClear();
    some.mockClear();
    view.rerender(<PlayCurrentMomentCockpit {...props} />);
    // Only the current scene membership check should remain.
    expect(find.mock.calls.length + some.mock.calls.length).toBeLessThanOrEqual(1);
    fireEvent.click(screen.getByRole("button", { name: "Party groups" }));
    expect(screen.getByRole("button", { name: "Resume Bath" })).toHaveTextContent("Courtyard");
    expect(screen.getByRole("button", { name: "Resume Exchange" })).toHaveTextContent("Tunnel Breach");
    const revised = readyWorldDeck(run, "plan", MARKDOWN.replace("Courtyard unique body.", "Updated yard."));
    view.rerender(<PlayCurrentMomentCockpit {...props} deck={revised} />);
    expect(screen.getByTestId("play-workspace-inspect")).toHaveTextContent("Updated yard.");
  });

  it("shows a handed-off card without advancing the live Run", () => {
    const onAuthoritativeRun = vi.fn();
    const deck = readyWorldDeck(worldRunRecord());
    render(<PlayCurrentMomentCockpit deck={deck} mutationStatus="idle" onMutationStatus={() => {}}
      onAuthoritativeRun={onAuthoritativeRun} initialInspectedSceneId="scene:courtyard" />);
    expect(screen.getByRole("combobox", { name: "Inspect scene" })).toHaveValue("scene:courtyard");
    expect(screen.getByRole("button", { name: "Make Courtyard current" })).toBeInTheDocument();
    expect(onAuthoritativeRun).not.toHaveBeenCalled();
  });

  it("resets the viewed card to the opening without moving the live scene", async () => {
    const user = userEvent.setup();
    const onAuthoritativeRun = vi.fn();
    const deck = readyWorldDeck(worldRunRecord({ progress: progress({ current_scene_id: "scene:courtyard" }) }));
    render(<PlayCurrentMomentCockpit deck={deck} mutationStatus="idle"
      onMutationStatus={() => {}} onAuthoritativeRun={onAuthoritativeRun} />);
    await user.click(screen.getByRole("button", { name: "Reset to opening card" }));
    expect(screen.getByRole("combobox", { name: "Inspect scene" })).toHaveValue("scene:tunnel");
    expect(screen.getByRole("option", { name: "Current: Courtyard" })).toBeInTheDocument();
    expect(onAuthoritativeRun).not.toHaveBeenCalled();
  });

  it("navigates from the inspected Scene and keeps Run record behind More by default", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("ResizeObserver", undefined);
    vi.stubGlobal("matchMedia", vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })));
    const inspect = vi.fn();
    render(<Harness onInspectedSceneChange={inspect} initialRun={runRecord({ progress: progress({ current_scene_id: "scene:tunnel" }) })} />);
    const shell = screen.getByTestId("play-cockpit-shell");
    expect(shell).toHaveAttribute("data-glance-collapsed", "true");
    expect(screen.queryByTestId("play-recorded-outcomes-body")).not.toBeInTheDocument();
    expect(document.querySelectorAll('[data-guided-control="progress"]')).toHaveLength(1);
    expect(screen.getByRole("combobox", { name: "Inspect scene" })).toHaveAttribute("data-guided-control","progress");
    await user.selectOptions(screen.getByRole("combobox", { name: "Inspect scene" }), "scene:courtyard");
    expect(inspect).toHaveBeenLastCalledWith("scene:courtyard");
    await user.click(screen.getByRole("button", { name: "Previous scene" }));
    expect(screen.getByTestId("play-workspace-inspect")).toHaveTextContent("North Gate");
    await user.click(screen.getByRole("button", { name: "Previous scene" }));
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel Breach");
    expect(inspect).toHaveBeenLastCalledWith(null);
    expect(screen.getByRole("button", { name: "Previous scene" })).toBeDisabled();
    expect(screen.getByRole("navigation", { name: "Card navigation" }).closest('[data-testid="surface-context-host"]')).not.toBeNull();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "More Play controls" }));
    await user.click(screen.getByRole("button", { name: "Run record" }));
    expect(screen.getByTestId("play-recorded-outcomes-body")).toBeInTheDocument();
    const more = screen.getByRole("button", { name: "More Play controls" });
    await waitFor(() => expect(more).toHaveFocus());
    expect(screen.getByTestId("play-central-workspace")).toHaveAttribute("inert");
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-glance-collapsed", "true"));
    expect(more).toHaveFocus();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("closes compact overlays on scene inspection and restores the visible Scenes control", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("ResizeObserver", undefined);
    vi.stubGlobal("matchMedia", vi.fn(() => ({
      matches: true,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })));
    render(
      <Harness
        initialRun={runRecord({
          progress: progress({ current_scene_id: "scene:tunnel" }),
        })}
      />,
    );

    const scenes = screen.getByRole("button", { name: "Contents" });
    await user.click(scenes);
    await user.click(screen.getByRole("button", { name: /Courtyard/ }));

    const inspectedHeading = screen.getByRole("heading", { name: "Courtyard" });
    await waitFor(() => expect(inspectedHeading).toHaveFocus());
    expect(scenes).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-glance-collapsed", "true");
    expect(screen.getByTestId("play-workspace-inspect")).toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();

    await user.keyboard("{Enter}");
    expect(screen.getByTestId("play-workspace-inspect")).toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();

    await user.keyboard("{Escape}");
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel unique body.");
    await waitFor(() => expect(scenes).toHaveFocus());
    expect(scenes).toHaveAttribute("aria-expanded", "false");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("dismisses an open compact panel before touching inspection and restores its trigger focus", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("ResizeObserver", undefined);
    vi.stubGlobal("matchMedia", vi.fn(() => ({
      matches: true,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })));
    render(<Harness />);

    const scenes = screen.getByRole("button", { name: "Contents" });
    const central = screen.getByTestId("play-central-workspace");
    await user.click(scenes);
    expect(central).toHaveAttribute("inert");
    expect(central).toHaveAttribute("aria-hidden", "true");
    await user.keyboard("{Escape}");
    await waitFor(() => expect(scenes).toHaveAttribute("aria-expanded", "false"));
    expect(central).not.toHaveAttribute("inert");
    await waitFor(() => expect(scenes).toHaveFocus());
    expect(screen.getByTestId("play-workspace-beat-only")).toBeInTheDocument();

    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("indexes outline choices once per beat and reuses paths when inspecting", ({ onTestFinished }) => {
    const original = HTMLDialogElement.prototype.showModal;
    HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
    onTestFinished(() => {
      if (original) HTMLDialogElement.prototype.showModal = original;
      else Reflect.deleteProperty(HTMLDialogElement.prototype, "showModal");
    });
    const deck = readyWorldDeck();
    const beat = deck.beats[0];
    const read = vi.fn(() => null);
    beat.choices.push({
      kind: "choice", id: "fork", title: "Fork", bodyText: "", beatId: beat.id,
      get sceneId() { return read(); },
      options: [{ kind: "option", id: "go", choiceId: "fork", title: "Go", bodyText: "" }],
    });
    deck.structure.options.push({ optionId: "go", choiceId: "fork", order: 0,
      activates: ["missing", beat.scenes[1].id, beat.id], suppresses: [] });
    beat.choices.push({
      kind: "choice", id: "gate", title: "Gate", bodyText: "", beatId: beat.id, sceneId: beat.scenes[1].id,
      options: [{ kind: "option", id: "enter", choiceId: "gate", title: "Enter", bodyText: "" }],
    });
    deck.structure.options.push({ optionId: "enter", choiceId: "gate", order: 1,
      activates: [beat.scenes[2].id], suppresses: [] });
    const props = { deck, currentSceneId: beat.scenes[0].id, collapsed: false, compact: false,
      onToggle: vi.fn(), onInspect: vi.fn(), toggleRef: { current: null },
      returnFocusRef: { current: null }, fallbackFocusRef: { current: null } };
    const view = render(<PlaySceneOutline {...props} inspectedSceneId={null} />);
    expect(read).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Flow outline" }));
    expect(within(screen.getByRole("list", { name: "Authored paths" })).getAllByRole("button")
      .map(button => button.textContent)).toEqual(["Go → North Gate", "Go → Survive the Current Breach (opens Tunnel Breach)"]);
    fireEvent.click(within(screen.getByLabelText("Scene map")).getByRole("button", { name: /North Gate/ }));
    expect(screen.getByRole("list", { name: "Authored paths" }).textContent).toBe("Enter → Courtyard");
    view.rerender(<PlaySceneOutline {...props} inspectedSceneId={beat.scenes[1].id} />);
    expect(read).toHaveBeenCalledTimes(1);
  });

  it("shows scenes in the outline and keeps the current scene in the central workspace", () => {
    render(<Harness />);
    expect(screen.getByRole("navigation", { name: "Contents" })).toHaveTextContent("Tunnel Breach");
    expect(screen.getByTestId("play-workspace-beat-only")).toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("keeps navigation metadata in More and returns directly to the selected current scene", async () => {
    const user = userEvent.setup();
    render(<Harness initialRun={runRecord({ progress: progress({ current_scene_id: "scene:tunnel" }) })} />);
    await user.selectOptions(screen.getByRole("combobox", { name: "Inspect scene" }), "scene:courtyard");
    const reading = screen.getByTestId("play-workspace-inspect");
    expect(within(reading).getByRole("heading", { name: "Courtyard" })).toBeInTheDocument();
    expect(within(reading).queryByTestId("play-inspect-current")).not.toBeInTheDocument();
    expect(within(reading).queryByTestId("play-beat-context-disclosure")).not.toBeInTheDocument();
    expect(within(reading).queryByRole("button", { name: "Back" })).not.toBeInTheDocument();
    expect(playDetails("play-inspect-current")).toHaveTextContent("Tunnel Breach");
    await user.selectOptions(screen.getByRole("combobox", { name: "Inspect scene" }), "scene:tunnel");
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel unique body.");
    expect(screen.queryByTestId("play-workspace-inspect")).not.toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("resumes both groups at their saved scenes after reopening Play", async () => {
    // Limit jsdom to the Party rules. Its :has() implementation misparses scene IDs containing colons.
    const css = readFileSync(new NodeURL("../playSurface.css", import.meta.url), "utf8");
    const start = css.indexOf(".play-party-menu {");
    expect(start).toBeGreaterThan(-1);
    render(<style>{css.slice(start, css.indexOf("@media", start))}</style>);
    const user = userEvent.setup();
    const initialRun = worldRunRecord({ progress: progress({ current_scene_id: "scene:tunnel" }) });
    let saved = initialRun;
    vi.mocked(liveApi.putWorldPlayRunProgress).mockImplementation(async (_id, _world, request) => {
      expect(request.expected_run_revision).toBe(saved.run_revision);
      saved = { ...saved, run_revision: saved.run_revision + 1, progress: request.progress };
      return saved;
    });
    const view = render(<WorldHarness initialRun={initialRun} />);
    await user.click(screen.getByRole("button", { name: "Party groups", exact: true }));
    const dialog = screen.getByRole("dialog", { name: "Party groups" });
    const name = within(dialog).getByRole("textbox", { name: "Group name" });
    expect(name).toBeVisible();
    name.focus();
    await user.keyboard("{Escape}");
    expect(dialog).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Party groups", exact: true })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Party groups", exact: true }));
    await user.type(screen.getByRole("textbox", { name: "Group name" }), "Tunnel team");
    await user.click(screen.getByRole("button", { name: "Start group at Tunnel Breach" }));
    await waitFor(() => expect(saved.progress.active_group).toBe("Tunnel team"));
    await user.selectOptions(screen.getByRole("combobox", { name: "Inspect scene" }), "scene:north-gate");
    await user.click(screen.getByRole("button", { name: "Make North Gate current" }));
    await waitFor(() => expect(saved.progress.current_scene_id).toBe("scene:north-gate"));
    await user.selectOptions(screen.getByRole("combobox", { name: "Inspect scene" }), "scene:courtyard");
    await user.click(screen.getByRole("button", { name: "Party groups · Tunnel team" }));
    await user.type(screen.getByRole("textbox", { name: "Group name" }), "Courtyard team");
    await user.click(screen.getByRole("button", { name: "Start group at Courtyard" }));
    await waitFor(() => expect(saved.progress.current_scene_id).toBe("scene:courtyard"));
    view.unmount();
    render(<WorldHarness initialRun={saved} />);
    await user.click(screen.getByRole("button", { name: "Party groups · Courtyard team", exact: true }));
    expect(screen.getByRole("button", { name: "Resume Tunnel team" })).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Resume Tunnel team" }));
    await waitFor(() => expect(saved.progress.current_scene_id).toBe("scene:north-gate"));
    await user.click(screen.getByRole("button", { name: "Party groups · Tunnel team" }));
    await user.click(screen.getByRole("button", { name: "Resume Courtyard team" }));
    await waitFor(() => expect(saved.progress.current_scene_id).toBe("scene:courtyard"));
  });

  it("leaves toolbar focus alone if Party is dismissed during a save", async () => {
    const user = userEvent.setup();
    const run = worldRunRecord({ progress: progress({
      current_scene_id: "scene:tunnel",
      group_scene_ids: { Exchange: "scene:tunnel", Bath: "scene:courtyard" },
      active_group: "Exchange",
    }) });
    let complete!: () => void;
    vi.mocked(liveApi.putWorldPlayRunProgress).mockImplementationOnce(async (_id, _world, request) => {
      await new Promise<void>(resolve => { complete = resolve; });
      return { ...run, run_revision: run.run_revision + 1, progress: request.progress };
    });
    render(<WorldHarness initialRun={run} />);
    await user.click(screen.getByRole("button", { name: "Party groups · Exchange" }));
    await user.click(screen.getByRole("button", { name: "Resume Bath" }));
    await waitFor(() => expect(complete).toBeTypeOf("function"));
    await user.keyboard("{Escape}");
    const more = screen.getByRole("button", { name: "More Play controls" });
    more.focus();
    complete();
    await waitFor(() => expect(screen.getByRole("button", { name: "Party groups · Bath" })).toBeVisible());
    expect(more).toHaveFocus();
    expect(screen.queryByRole("dialog", { name: "Party groups" })).not.toBeInTheDocument();
  });

  it("saves a session fork for later, enters it, reopens it, and rejoins the prepared scene", async () => {
    const user = userEvent.setup();
    const initialRun = worldRunRecord({progress:progress({current_scene_id:"scene:tunnel"})});
    let saved = initialRun;
    let finishCreate!: () => void;
    vi.mocked(liveApi.putWorldPlayRunProgress).mockImplementation(async (_id,_world,request) => {
      if (saved === initialRun) await new Promise<void>(resolve => { finishCreate = resolve; });
      expect(request.expected_run_revision).toBe(saved.run_revision);
      saved = {...saved,run_revision:saved.run_revision+1,progress:request.progress};
      return saved;
    });
    const view = render(<WorldHarness initialRun={initialRun}/>);
    expect(screen.queryByRole("heading", { name: "Session forks" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button",{name:"Add session fork"}));
    expect(screen.getByRole("heading", { name: "Session forks" })).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Cancel", exact: true }));
    expect(screen.getByRole("button", { name: "Add session fork" })).toHaveFocus();
    await user.click(screen.getByRole("button",{name:"Add session fork"}));
    await user.type(screen.getByRole("textbox",{name:"Fork title"}),"Follow the runner");
    await user.type(screen.getByRole("textbox",{name:"GM cue"}),"A runner drops the key.");
    await user.click(screen.getByRole("button",{name:"Save for this session"}));
    const notes = screen.getByRole("button", { name: "Notes · Tunnel Breach" });
    notes.focus();
    finishCreate();
    expect(await screen.findByRole("button", { name: "Enter Follow the runner" })).toBeVisible();
    expect(notes).toHaveFocus();
    expect(saved.progress.session_forks).toHaveLength(1);
    expect(saved.progress.current_scene_id).toBe("scene:tunnel");
    expect(saved.progress.active_fork_id).toBeUndefined();
    expect(saved.progress.session_forks?.[0].visited).toBe(false);
    expect(saved.progress.session_forks?.[0].rejoin_scene_id).toBeNull();
    await user.click(screen.getByRole("button",{name:"Enter Follow the runner"}));
    expect(await screen.findByRole("heading",{name:"Follow the runner"})).toBeInTheDocument();
    expect(saved.progress.session_forks?.[0].visited).toBe(true);
    const id = saved.progress.active_fork_id!;
    await user.click(screen.getByRole("button",{name:"Notes · Follow the runner"}));
    await user.type(screen.getByRole("textbox",{name:"Scene note"}),"The party grabbed the key.");
    await waitFor(()=>expect(saved.progress.notes_by_element_id[id]).toBe("The party grabbed the key."));
    const current = saved;
    view.unmount();
    render(<WorldHarness initialRun={current} kind="plan"/>);
    expect(screen.getByText("A runner drops the key.")).toBeInTheDocument();
    await user.selectOptions(screen.getByRole("combobox",{name:"Rejoin prepared scene"}),"scene:courtyard");
    await user.click(screen.getByRole("button",{name:"Rejoin Courtyard"}));
    await waitFor(()=>expect(saved.progress.current_scene_id).toBe("scene:courtyard"));
    expect(saved.progress.active_fork_id).toBeUndefined();
    expect(saved.progress.session_forks).toEqual([
      {...current.progress.session_forks![0],rejoin_scene_id:"scene:courtyard"},
    ]);
    expect(saved.progress.notes_by_element_id[id]).toBe("The party grabbed the key.");
    expect(await screen.findByRole("heading",{name:"Courtyard"})).toBeInTheDocument();
    const keep = await screen.findByRole("link",{name:"Keep Follow the runner in adventure"});
    const target = new URL(keep.getAttribute("href")!, window.location.origin);
    expect(target.pathname).toBe("/adventure");
    expect(target.searchParams.has("mode")).toBe(false);
    expect(target.searchParams.get("documentId")).toBe(initialRun.playable_artifact_id);
    expect(target.searchParams.get("fromRun")).toBe(initialRun.run_id);
    expect(target.searchParams.get("keepFork")).toBe(id);
  });

  it("inspects another Scene without writing progress and labels inspection", async () => {
    const user = userEvent.setup();
    render(
      <Harness
        initialRun={runRecord({
          progress: progress({ current_scene_id: "scene:tunnel" }),
        })}
      />,
    );
    await user.click(screen.getByRole("button", { name: /Courtyard/ }));
    expect(screen.getByTestId("play-workspace-inspect")).toBeInTheDocument();
    expect(playDetails("play-inspect-scene")).toHaveTextContent(/Viewing: .* · Courtyard/);
    expect(playDetails("play-inspect-current")).toHaveTextContent(/Run position: .* · Tunnel Breach/);
    expect(screen.getByRole("heading", { name: "Courtyard" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Contents" }).querySelector('[data-current="true"]')).toHaveTextContent("Tunnel Breach");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("lists Scenes from every Beat and only changes current position after explicit Make Current", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockResolvedValue(
      breachRun({
        run_revision: 5,
        progress: breachProgress({
          current_beat_id: "beat:lower-tunnels",
          current_scene_id: "scene:lower-cistern",
        }),
      }),
    );
    render(<BreachHarness />);

    const lowerBeatScene = screen.getByRole("button", { name: /Lower Cistern/ });
    expect(lowerBeatScene).toBeInTheDocument();
    await user.click(lowerBeatScene);
    expect(screen.getByTestId("play-workspace-inspect")).toHaveTextContent("Lower Cistern");
    expect(playDetails("play-inspect-current")).toHaveTextContent("Run position: Hold the Breach · North Gate");
    expect(playDetails("play-inspect-scene")).toHaveTextContent("Viewing: Lower Tunnels · Lower Cistern");
    const viewingBeat = playDetails("play-beat-context-disclosure");
    expect(viewingBeat).toHaveAttribute("data-beat-id", "beat:lower-tunnels");
    expect(viewingBeat).toHaveAttribute("data-beat-resolved", "false");
    expect(viewingBeat).toHaveTextContent("optional · Not marked resolved");
    await user.click(within(viewingBeat).getByText("Lower Tunnels"));
    expect(viewingBeat).toHaveTextContent("Following the brood deeper turns the defense");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Make Lower Cistern current" }));
    await waitFor(() => expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(vi.mocked(liveApi.putPlayRunProgress).mock.calls[0]?.[1]).toEqual({
      expected_run_revision: 4,
      progress: expect.objectContaining({
        current_beat_id: "beat:lower-tunnels",
        current_scene_id: "scene:lower-cistern",
        selections: {},
        notes_by_element_id: {},
      }),
    });
    expect(screen.getByRole("navigation", { name: "Contents" }).querySelector('[data-current="true"]')).toHaveTextContent("Lower Cistern");
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Water echoes below the broken gate.");
  });

  it("returns from inspection to the authoritative current moment", async () => {
    const user = userEvent.setup();
    render(
      <Harness
        initialRun={runRecord({
          progress: progress({ current_scene_id: "scene:tunnel" }),
        })}
      />,
    );
    await user.click(screen.getByRole("button", { name: /Courtyard/ }));
    await user.click(screen.getByRole("button", { name: "Return to current" }));
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel unique body.");
    expect(screen.queryByTestId("play-workspace-inspect")).not.toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByTestId("play-beat-context-toggle")).toHaveFocus();
    });
  });

  it("restores inspection focus to the outline when the outline is collapsed", async () => {
    const user = userEvent.setup();
    render(
      <Harness
        initialRun={runRecord({
          progress: progress({ current_scene_id: "scene:tunnel" }),
        })}
      />,
    );
    await user.click(screen.getByRole("button", { name: /Courtyard/ }));
    await user.click(screen.getByTestId("play-beat-context-toggle"));
    expect(screen.getByTestId("play-beat-context-toggle")).toHaveAttribute("aria-expanded", "false");
    await user.click(screen.getByRole("button", { name: "Return to current" }));
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel unique body.");
    await waitFor(() => {
      expect(screen.getByTestId("play-beat-context-toggle")).toHaveFocus();
    });
  });

  it("Make Current sends one CAS with Beat and Scene and preserves unrelated progress", async () => {
    const user = userEvent.setup();
    const initial = runRecord({
      progress: progress({
        resolved_beat_ids: ["beat:survive"],
        selections: { "choice:keep": "option:keep" },
        notes_by_element_id: { "scene:tunnel": "keep me" },
      }),
    });
    const updated = runRecord({
      run_revision: 5,
      progress: progress({
        current_scene_id: "scene:tunnel",
        resolved_beat_ids: ["beat:survive"],
        selections: { "choice:keep": "option:keep" },
        notes_by_element_id: { "scene:tunnel": "keep me" },
      }),
    });
    vi.mocked(liveApi.putPlayRunProgress).mockResolvedValue(updated);
    render(<Harness initialRun={initial} />);

    await user.click(screen.getByRole("button", { name: "Make Tunnel Breach current" }));

    await waitFor(() => expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(vi.mocked(liveApi.putPlayRunProgress).mock.calls[0]?.[0]).toBe(RUN_ID);
    expect(vi.mocked(liveApi.putPlayRunProgress).mock.calls[0]?.[1]).toEqual({
      expected_run_revision: 4,
      progress: expect.objectContaining({
        current_beat_id: "beat:survive",
        current_scene_id: "scene:tunnel",
        resolved_beat_ids: ["beat:survive"],
        selections: { "choice:keep": "option:keep" },
        notes_by_element_id: { "scene:tunnel": "keep me" },
      }),
    });
    expect(await screen.findByTestId("play-workspace-current")).toHaveTextContent("Tunnel unique body.");
  });

  it("does not double-submit Make Current while saving", async () => {
    const user = userEvent.setup();
    let resolvePut: (run: PlayRunRecord) => void = () => undefined;
    vi.mocked(liveApi.putPlayRunProgress).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolvePut = resolve;
        }),
    );
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Make Tunnel Breach current" }));
    expect(await screen.findByTestId("play-saving")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Make North Gate current" }));
    expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1);
    resolvePut(runRecord({
      run_revision: 5,
      progress: progress({ current_scene_id: "scene:tunnel" }),
    }));
    expect(await screen.findByTestId("play-workspace-current")).toHaveTextContent("Tunnel unique body.");
  });

  it("does not claim the requested Scene after a 409", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockRejectedValue(new LiveApiError("CAS conflict", 409));
    vi.mocked(liveApi.getPlayRun).mockResolvedValue(
      runRecord({
        run_revision: 9,
        progress: progress({ current_scene_id: "scene:north-gate" }),
      }),
    );
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Make Tunnel Breach current" }));
    expect(await screen.findByTestId("play-cas-conflict")).toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1);
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(RUN_ID);
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("North Gate unique body.");
    expect(screen.queryByTestId("play-workspace-current")).not.toHaveTextContent("Tunnel unique body.");
  });

  it("writes World current-Scene progress through V2 and reconciles with the same World", async () => {
    const user = userEvent.setup();
    const updated = worldRunRecord({
      run_revision: 9,
      progress: progress({ current_scene_id: "scene:tunnel" }),
    });
    vi.mocked(liveApi.putWorldPlayRunProgress).mockRejectedValue(new LiveApiError("CAS conflict", 409));
    vi.mocked(liveApi.getWorldPlayRun).mockResolvedValue(updated);
    render(<WorldHarness />);

    await user.click(screen.getByRole("button", { name: "Make Tunnel Breach current" }));

    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledWith(RUN_ID, "longmont-c2", {
      expected_run_revision: 4,
      progress: expect.objectContaining({
        current_beat_id: "beat:survive",
        current_scene_id: "scene:tunnel",
      }),
    });
    expect(await screen.findByTestId("play-cas-conflict")).toBeInTheDocument();
    expect(liveApi.getWorldPlayRun).toHaveBeenCalledWith(RUN_ID, "longmont-c2");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    expect(liveApi.getPlayRun).not.toHaveBeenCalled();
    expect(screen.getByRole("navigation", { name: "Contents" }).querySelector('[data-current="true"]')).toHaveTextContent("Tunnel Breach");
  });

  it("keeps the note dock collapsed and bound to the current scene while inspecting another", async () => {
    const user = userEvent.setup();
    render(<WorldHarness initialRun={currentWorldRun({
      notes_by_element_id: { "scene:north-gate": "Current scene note" },
    })} />);
    const toggle = screen.getByRole("button", { name: /^Notes ·/ });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByLabelText("Scene note")).not.toBeVisible();
    await user.click(toggle);
    expect(screen.getByLabelText("Scene note")).toHaveFocus();
    expect(screen.getByLabelText("Scene note")).toHaveValue("Current scene note");
    await user.click(screen.getByRole("button", { name: /Tunnel Breach/ }));
    expect(toggle).toHaveAccessibleName("Notes · current scene North Gate");
    expect(screen.getByLabelText("Scene note")).toHaveValue("Current scene note");
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await user.click(toggle);
    expect(screen.getByLabelText("Scene note")).toHaveValue("Current scene note");
    await user.keyboard("{Escape}");
    expect(toggle).toHaveFocus();
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByTestId("play-workspace-inspect")).toBeInTheDocument();
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
  });

  it("retains each current-scene draft across A to B to A without using the inspected target", () => {
    const a = currentWorldRun();
    const b = currentWorldRun({ current_scene_id: "scene:tunnel" });
    const props = { mutationStatus: "idle" as const, onMutationStatus: vi.fn(), onAuthoritativeRun: vi.fn() };
    const view = render(<PlayCurrentMomentCockpit {...props} deck={readyWorldDeck(a)} />);
    fireEvent.change(sceneNoteField(), { target: { value: "North draft" } });
    view.rerender(<PlayCurrentMomentCockpit {...props} deck={readyWorldDeck(b)} />);
    expect(screen.getByRole("button", { name: /^Notes ·/ })).toHaveAccessibleName("Notes · Tunnel Breach");
    expect(sceneNoteField()).toHaveValue("");
    fireEvent.change(sceneNoteField(), { target: { value: "Tunnel draft" } });
    view.rerender(<PlayCurrentMomentCockpit {...props} deck={readyWorldDeck(a)} />);
    expect(sceneNoteField()).toHaveValue("North draft");
    view.rerender(<PlayCurrentMomentCockpit {...props} deck={readyWorldDeck(b)} />);
    expect(sceneNoteField()).toHaveValue("Tunnel draft");
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
  });

  it("autosaves and acknowledges a World-owned marker-v2 Scene note through the fenced writer", async () => {
    const user = userEvent.setup();
    const updated = worldRunRecord({
      run_revision: 5,
      progress: progress({
        current_scene_id: "scene:north-gate",
        selections: { "choice:keep": "option:hold" },
        notes_by_element_id: {
          "scene:tunnel": "Keep the other Scene note.",
          "scene:north-gate": "Gate held until dawn.",
        },
      }),
    });
    vi.mocked(liveApi.putWorldPlayRunProgress).mockResolvedValue(updated);
    render(<WorldHarness initialRun={currentWorldRun({
      selections: { "choice:keep": "option:hold" },
      notes_by_element_id: { "scene:tunnel": "Keep the other Scene note." },
    })} />);

    await user.type(sceneNoteField(), "Gate held until dawn.");

    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledWith(RUN_ID, "longmont-c2", {
      expected_run_revision: 4,
      progress: expect.objectContaining({
        current_scene_id: "scene:north-gate",
        selections: { "choice:keep": "option:hold" },
        notes_by_element_id: {
          "scene:tunnel": "Keep the other Scene note.",
          "scene:north-gate": "Gate held until dawn.",
        },
      }),
    });
    expect(await screen.findByText("Saved in this Run.")).toBeInTheDocument();
    expect(sceneNoteField()).toHaveValue("Gate held until dawn.");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    expect(storedSceneNoteCache()).toBeNull();
  });

  it("hydrates the Scene note from canonical Run progress without writing on mount", async () => {
    render(<WorldHarness initialRun={currentWorldRun({
      notes_by_element_id: { "scene:north-gate": "Canonical Run note." },
    })} />);

    expect(sceneNoteField()).toHaveValue("Canonical Run note.");
    expect(screen.getByText("Saved in this Run.")).toBeInTheDocument();
    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
    expect(storedSceneNoteCache()).toBeNull();
  });

  it("keeps the draft when a successful response does not contain the exact submitted note", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putWorldPlayRunProgress).mockResolvedValue(worldRunRecord({
      run_revision: 5,
      progress: progress({
        current_scene_id: "scene:north-gate",
        notes_by_element_id: { "scene:north-gate": "Different server note" },
      }),
    }));
    render(<WorldHarness initialRun={currentWorldRun()} />);
    await user.type(sceneNoteField(), "Submitted draft");

    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(sceneNoteField()).toHaveValue("Submitted draft");
    expect(screen.getByTestId("play-scene-note-status")).toHaveTextContent(
      "Not saved. Another update changed this Run",
    );
    expect(screen.queryByText("Saved in this Run.")).not.toBeInTheDocument();
    expect(storedSceneNoteCache()?.value.failure).toBe("unconfirmed");
    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1);
  });

  it("retains a newer edit while an earlier Scene note snapshot is in flight", async () => {
    const user = userEvent.setup();
    const pending: Array<(run: WorldPlayRunRecordV2) => void> = [];
    vi.mocked(liveApi.putWorldPlayRunProgress).mockImplementation(() => new Promise((resolve) => {
      pending.push(resolve);
    }));
    render(<WorldHarness initialRun={currentWorldRun()} />);
    const note = sceneNoteField();

    await user.type(note, "First");
    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));
    await user.type(note, " newer edit");
    expect(note).toHaveValue("First newer edit");
    expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1);

    const firstResponse = pending.shift();
    if (!firstResponse) throw new Error("expected the first note save to be pending");
    firstResponse(worldRunRecord({
      run_revision: 5,
      progress: progress({
        current_scene_id: "scene:north-gate",
        notes_by_element_id: { "scene:north-gate": "First" },
      }),
    }));

    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(2));
    expect(vi.mocked(liveApi.putWorldPlayRunProgress).mock.calls[1]?.[2]).toEqual({
      expected_run_revision: 5,
      progress: expect.objectContaining({
        notes_by_element_id: { "scene:north-gate": "First newer edit" },
      }),
    });
    const secondResponse = pending.shift();
    if (!secondResponse) throw new Error("expected the newer note save to be pending");
    secondResponse(worldRunRecord({
      run_revision: 6,
      progress: progress({
        current_scene_id: "scene:north-gate",
        notes_by_element_id: { "scene:north-gate": "First newer edit" },
      }),
    }));
    expect(await screen.findByText("Saved in this Run.")).toBeInTheDocument();
    expect(sceneNoteField()).toHaveValue("First newer edit");
  });

  it("restores a newer draft as unknown when reloaded during an older in-flight save", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putWorldPlayRunProgress).mockImplementation(
      () => new Promise(() => undefined),
    );
    const firstMount = render(<WorldHarness initialRun={currentWorldRun()} />);
    const note = sceneNoteField();
    await user.type(note, "First");
    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));
    await user.type(note, " newer edit");
    expect(note).toHaveValue("First newer edit");
    expect(storedSceneNoteCache()?.value.text).toBe("First newer edit");
    expect(storedSceneNoteCache()?.value.sentText).toBe("First");
    firstMount.unmount();

    render(<WorldHarness initialRun={currentWorldRun()} />);
    expect(sceneNoteField()).toHaveValue("First newer edit");
    expect(screen.getByTestId("play-scene-note-status")).toHaveTextContent(
      "previous save result is unknown",
    );
    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1);
  });

  it("ignores a late Scene note response after the Run's pinned Playable changes", async () => {
    const user = userEvent.setup();
    let resolveWrite: ((run: WorldPlayRunRecordV2) => void) | undefined;
    const onAuthoritativeRun = vi.fn();
    vi.mocked(liveApi.putWorldPlayRunProgress).mockImplementation(() => new Promise((resolve) => {
      resolveWrite = resolve;
    }));
    const initial = currentWorldRun();
    const view = render(
      <PlayCurrentMomentCockpit
        deck={readyWorldDeck(initial)}
        mutationStatus="idle"
        onMutationStatus={vi.fn()}
        onAuthoritativeRun={onAuthoritativeRun}
      />,
    );
    await user.type(sceneNoteField(), "Bound to old Playable");
    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));

    const rebound = worldRunRecord({
      playable_revision: 4,
      playable_work_revision_id: "22222222-2222-4222-8222-222222222222",
      run_revision: 5,
      progress: progress({ current_scene_id: "scene:north-gate" }),
    });
    view.rerender(
      <PlayCurrentMomentCockpit
        deck={readyWorldDeck(rebound)}
        mutationStatus="idle"
        onMutationStatus={vi.fn()}
        onAuthoritativeRun={onAuthoritativeRun}
      />,
    );
    const acknowledge = resolveWrite;
    if (!acknowledge) throw new Error("expected the old-binding note write to be pending");
    acknowledge(worldRunRecord({
      run_revision: 5,
      progress: progress({
        current_scene_id: "scene:north-gate",
        notes_by_element_id: { "scene:north-gate": "Bound to old Playable" },
      }),
    }));

    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(onAuthoritativeRun).not.toHaveBeenCalled();
    expect(sceneNoteField()).toHaveValue("");
    expect(screen.queryByText("Saved in this Run.")).not.toBeInTheDocument();
  });

  it("recovers an intentional empty browser draft without replaying it after reload", async () => {
    const user = userEvent.setup();
    const initial = currentWorldRun();
    const firstMount = render(<WorldHarness initialRun={initial} />);
    const note = sceneNoteField();
    await user.type(note, "temporary");
    await user.clear(note);

    const cached = storedSceneNoteCache();
    expect(cached?.value.text).toBe("");
    expect(cached?.value.basisPresent).toBe(false);
    firstMount.unmount();

    const updated = worldRunRecord({
      run_revision: 5,
      progress: progress({ current_scene_id: "scene:north-gate", notes_by_element_id: { "scene:north-gate": "" } }),
    });
    vi.mocked(liveApi.putWorldPlayRunProgress).mockResolvedValue(updated);
    render(<WorldHarness initialRun={initial} />);
    expect(sceneNoteField()).toHaveValue("");
    expect(await screen.findByText("Recovered browser draft; unsaved in this Run. Save it when ready.")).toBeInTheDocument();
    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Save recovered note" }));
    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(vi.mocked(liveApi.putWorldPlayRunProgress).mock.calls[0]?.[2].progress.notes_by_element_id)
      .toEqual({ "scene:north-gate": "" });
    expect(await screen.findByText("Saved in this Run.")).toBeInTheDocument();
  });

  it.each([
    ["409 conflict", "conflict", new LiveApiError("CAS conflict", 409), true],
    ["422 rejection", "rejected", new LiveApiError("invalid progress", 422), true],
    ["unknown outcome", "unknown", new Error("network down"), true],
    ["unknown outcome with failed reread", "unknown", new Error("network down"), false],
  ] as const)("keeps a %s Scene note draft across reload without automatic replay", async (_label, failure, error, rereadSucceeds) => {
    const user = userEvent.setup();
    const serverRun = currentWorldRun({
      run_revision: 9,
      notes_by_element_id: { "scene:north-gate": "Server version" },
    });
    vi.mocked(liveApi.putWorldPlayRunProgress).mockRejectedValueOnce(error);
    if (rereadSucceeds) {
      vi.mocked(liveApi.getWorldPlayRun).mockResolvedValue(serverRun);
    } else {
      vi.mocked(liveApi.getWorldPlayRun).mockRejectedValue(new Error("Run reload failed"));
    }
    const firstMount = render(<WorldHarness initialRun={currentWorldRun()} />);
    await user.type(sceneNoteField(), "Keep this local draft");
    await user.click(screen.getByRole("button", { name: "Save note now" }));
    await waitFor(() => expect(storedSceneNoteCache()?.value.failure).toBe(failure));
    expect(sceneNoteField()).toHaveValue("Keep this local draft");
    expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1);
    firstMount.unmount();

    render(<WorldHarness initialRun={serverRun} />);
    expect(sceneNoteField()).toHaveValue("Keep this local draft");
    expect(screen.getByTestId("play-scene-note-status")).toHaveTextContent(
      failure === "conflict" || !rereadSucceeds
        ? "Another update changed this Run"
        : failure === "unknown"
          ? "previous save result is unknown"
          : "Run rejected this note",
    );
    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1);
  });

  it("quarantines a browser draft whose pinned Playable binding no longer matches", async () => {
    const user = userEvent.setup();
    const initial = currentWorldRun();
    const firstMount = render(<WorldHarness initialRun={initial} />);
    await user.type(sceneNoteField(), "Old binding draft");
    const cached = storedSceneNoteCache();
    if (!cached) throw new Error("expected the browser draft cache");
    firstMount.unmount();
    localStorage.setItem(cached.key, JSON.stringify({ ...cached.value, playableRevision: 2 }));

    render(<WorldHarness initialRun={initial} />);
    expect(sceneNoteField()).toHaveValue("");
    expect(await screen.findByTestId("play-scene-note-storage-warning")).toHaveTextContent(
      "belongs to a different or unreadable Run version and was not restored",
    );
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
  });

  it("resolves saved choice scenes in the notes pass and keeps missing targets read-only", () => {
    const deck = readyWorldDeck(currentWorldRun());
    const beat = deck.beats[0];
    const read = vi.fn((index: number) => `scene:${index}`);
    const sample = beat.scenes[0];
    beat.scenes = Array.from({ length: 40 }, (_, index) => ({
      ...sample, get id() { return read(index); }, title: `Room ${index}`,
    }));
    beat.choices = Array.from({ length: 41 }, (_, index) => {
      const id = `choice:${index}`;
      deck.run.progress.selections[id] = `option:${index}`;
      return { kind: "choice", id, title: `Fork ${index}`, bodyText: "", beatId: beat.id, sceneId: `scene:${index}`,
        options: [{ kind: "option", id: `option:${index}`, choiceId: id, title: "Enter", bodyText: "" }] };
    });
    const onInspect = vi.fn();
    render(<PlayRecordedOutcomes deck={deck} collapsed={false} onToggle={vi.fn()} onInspect={onInspect} />);
    expect(read).toHaveBeenCalledTimes(40);
    const rows = within(screen.getByTestId("play-recorded-choices")).getAllByRole("listitem");
    expect(rows[39]).toHaveTextContent("Room 39");
    fireEvent.click(within(rows[39]).getByRole("button", { name: "Open scene" }));
    expect(onInspect.mock.calls[0][0]).toBe(beat.scenes[39]);
    expect(rows[40]).toHaveTextContent(beat.title);
    expect(within(rows[40]).queryByRole("button")).toBeNull();
  });

  it("reads other saved notes only when Run record opens and refreshes on a newer deck", () => {
    const deck = readyWorldDeck(currentWorldRun());
    const read = vi.fn(() => "Courtyard note");
    Object.defineProperty(deck.run.progress.notes_by_element_id, "scene:courtyard", { get: read, enumerable: true });
    const props = { mutationStatus: "idle" as const, onMutationStatus: vi.fn(), onAuthoritativeRun: vi.fn() };
    const view = render(<PlayCurrentMomentCockpit {...props} deck={deck} />);
    fireEvent.change(sceneNoteField(), { target: { value: "Gate" } });
    expect(read).not.toHaveBeenCalled();
    openRunRecord();
    expect(screen.getByTestId("play-recorded-notes")).toHaveTextContent("Courtyard note");
    read.mockClear();
    fireEvent.change(sceneNoteField(), { target: { value: "Gate draft" } });
    expect(read).not.toHaveBeenCalled();
    const updated = currentWorldRun({ notes_by_element_id: { "scene:courtyard": "Newer note" } });
    view.rerender(<PlayCurrentMomentCockpit {...props} deck={readyWorldDeck({ ...updated, run_revision: 5 })} />);
    expect(screen.getByTestId("play-recorded-notes")).toHaveTextContent("Newer note");
  });

  it("reuses Contents and scene controls during note edits and refreshes it on scene inspection", () => {
    const deck = readyWorldDeck(currentWorldRun());
    const courtyard = deck.beats[0].scenes.find(scene => scene.id === "scene:courtyard")!;
    const title = vi.fn().mockReturnValue(courtyard.title);
    Object.defineProperty(courtyard, "title", { get: title, configurable: true });
    const read = vi.fn().mockReturnValue(courtyard.bodyContent);
    Object.defineProperty(courtyard, "bodyContent", { get: read, configurable: true });
    render(<PlayCurrentMomentCockpit deck={deck} mutationStatus="idle" onMutationStatus={vi.fn()} onAuthoritativeRun={vi.fn()} />);
    const field = sceneNoteField();
    expect(read).toHaveBeenCalled();
    expect(title).toHaveBeenCalled();
    title.mockClear();
    read.mockClear();
    for (const text of ["G", "Ga", "Gat", "Gate"]) fireEvent.change(field, { target: { value: text } });
    expect(title).not.toHaveBeenCalled();
    expect(read).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Show scene: Courtyard" }));
    expect(screen.getByRole("combobox", {name: "Inspect scene"})).toHaveValue("scene:courtyard");
    expect(screen.getByRole("button", { name: "Make Courtyard current" })).toBeVisible();
    expect(read).toHaveBeenCalled();
  });

  it("reports scene note status changes without re-notifying the parent for each character", () => {
    const notify = vi.fn();
    const props = { mutationStatus: "idle" as const, onMutationStatus: vi.fn(), onAuthoritativeRun: vi.fn(), onNoteUnsubmittedChange: notify };
    const run = currentWorldRun();
    const view = render(<PlayCurrentMomentCockpit {...props} deck={readyWorldDeck(run)} />);
    const field = sceneNoteField();
    expect(notify).toHaveBeenLastCalledWith(false);
    notify.mockClear();
    for (const text of ["G", "Ga", "Gat", "Gate"]) {
      fireEvent.change(field, { target: { value: text } });
      expect(storedSceneNoteCache()?.value.text).toBe(text);
    }
    expect(notify.mock.calls).toEqual([[true]]);
    notify.mockClear();
    view.rerender(<PlayCurrentMomentCockpit {...props} deck={readyWorldDeck({ ...run, run_revision: run.run_revision + 1 })} />);
    expect(notify).toHaveBeenLastCalledWith(true);
    view.unmount();
    expect(notify).toHaveBeenLastCalledWith(false);
  });

  it("keeps a local draft unsaved when the server note changed before autosave", async () => {
    const user = userEvent.setup();
    const initial = currentWorldRun({
      notes_by_element_id: { "scene:north-gate": "Original server note" },
    });
    const concurrent = worldRunRecord({
      run_revision: 5,
      progress: progress({
        current_scene_id: "scene:north-gate",
        notes_by_element_id: { "scene:north-gate": "Concurrent server note" },
      }),
    });
    const view = render(
      <PlayCurrentMomentCockpit
        deck={readyWorldDeck(initial)}
        mutationStatus="idle"
        onMutationStatus={vi.fn()}
        onAuthoritativeRun={vi.fn()}
      />,
    );
    await user.clear(sceneNoteField());
    await user.type(sceneNoteField(), "Local note draft");

    view.rerender(
      <PlayCurrentMomentCockpit
        deck={readyWorldDeck(concurrent)}
        mutationStatus="idle"
        onMutationStatus={vi.fn()}
        onAuthoritativeRun={vi.fn()}
      />,
    );
    expect(sceneNoteField()).toHaveValue("Local note draft");
    expect(screen.getByTestId("play-scene-note-status")).toHaveTextContent(
      "Another update changed this Run",
    );
    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();

    const acknowledged = worldRunRecord({
      run_revision: 6,
      progress: progress({
        current_scene_id: "scene:north-gate",
        notes_by_element_id: { "scene:north-gate": "Local note draft" },
      }),
    });
    vi.mocked(liveApi.putWorldPlayRunProgress).mockResolvedValue(acknowledged);
    await user.click(screen.getByRole("button", { name: "Save note after review" }));
    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(vi.mocked(liveApi.putWorldPlayRunProgress).mock.calls[0]?.[2]).toEqual({
      expected_run_revision: 5,
      progress: expect.objectContaining({
        notes_by_element_id: { "scene:north-gate": "Local note draft" },
      }),
    });
    expect(await screen.findByText("Saved in this Run.")).toBeInTheDocument();
  });

  it("warns on a corrupt recovery cache and keeps canonical progress editable", async () => {
    const user = userEvent.setup();
    const initial = currentWorldRun({
      notes_by_element_id: { "scene:north-gate": "Canonical note" },
    });
    const firstMount = render(<WorldHarness initialRun={initial} />);
    await user.clear(sceneNoteField());
    await user.type(sceneNoteField(), "Local draft");
    const cached = storedSceneNoteCache();
    if (!cached) throw new Error("expected the browser draft cache");
    firstMount.unmount();
    localStorage.setItem(cached.key, "{invalid json");

    render(<WorldHarness initialRun={initial} />);
    expect(sceneNoteField()).toHaveValue("Canonical note");
    expect(await screen.findByTestId("play-scene-note-storage-warning")).toHaveTextContent(
      "A browser note draft could not be read",
    );
    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
  });

  it("keeps the in-memory Scene note editable when browser recovery storage fails", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putWorldPlayRunProgress).mockImplementation(
      () => new Promise(() => undefined),
    );
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("quota exceeded");
    });
    const firstMount = render(<WorldHarness initialRun={currentWorldRun()} />);
    const note = sceneNoteField();
    await user.type(note, "In-memory note");
    expect(note).toHaveValue("In-memory note");
    expect(screen.getByTestId("play-scene-note-storage-warning")).toHaveTextContent(
      "Browser recovery storage is unavailable",
    );
    await waitFor(() => expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(screen.getByTestId("play-scene-note-status")).toHaveTextContent("Saving note to this Run");
    firstMount.unmount();
  });

  it("reconciles an unknown mutation outcome from the exact Run", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockRejectedValue(new Error("network down"));
    vi.mocked(liveApi.getPlayRun).mockResolvedValue(
      runRecord({
        progress: progress({ current_scene_id: "scene:tunnel" }),
      }),
    );
    render(
      <Harness
        initialRun={runRecord({
          progress: progress({ current_scene_id: "scene:tunnel" }),
        })}
      />,
    );
    await user.click(screen.getByRole("button", { name: /Courtyard/ }));
    await user.click(screen.getByRole("button", { name: "Make Courtyard current" }));
    expect(await screen.findByTestId("play-unknown-outcome")).toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1);
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(RUN_ID);
    expect(screen.getByRole("navigation", { name: "Contents" }).querySelector('[data-current="true"]')).toHaveTextContent("Tunnel Breach");
    expect(within(screen.getByTestId("play-workspace-inspect")).getByRole("heading", { name: "Courtyard" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Make Courtyard current" })).not.toBeInTheDocument();
    expect(playDetails("play-inspect-scene")).toHaveTextContent(/Viewing: .* · Courtyard/);
  });

  it("Back uses the new authoritative current Scene if Runtime changed during inspection", async () => {
    const user = userEvent.setup();
    const initial = runRecord({
      progress: progress({ current_scene_id: "scene:tunnel" }),
    });
    function LiveHarness() {
      const [deck, setDeck] = useState(() => readyDeck(initial));
      const [mutationStatus, setMutationStatus] = useState<RunbookMutationStatus>("idle");
      return (
        <>
          <button
            type="button"
            onClick={() =>
              setDeck((current) =>
                overlayRuntimeOnV2Ready(
                  current,
                  runRecord({
                    run_revision: 8,
                    progress: progress({ current_scene_id: "scene:north-gate" }),
                  }),
                ) ?? current
              )
            }
          >
            Simulate writer
          </button>
          <PlayCurrentMomentCockpit
            deck={deck}
            mutationStatus={mutationStatus}
            onMutationStatus={setMutationStatus}
            onAuthoritativeRun={(run) =>
              setDeck((current) => overlayRuntimeOnV2Ready(current, run) ?? current)
            }
          />
        </>
      );
    }
    render(<LiveHarness />);
    await user.click(screen.getByRole("button", { name: /Courtyard/ }));
    await user.click(screen.getByRole("button", { name: "Simulate writer" }));
    expect(playDetails("play-inspect-scene")).toHaveTextContent(/Viewing: .* · Courtyard/);
    await user.click(screen.getByRole("button", { name: "Return to current" }));
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("North Gate unique body.");
    expect(within(screen.getByTestId("play-central-workspace")).queryByText("Tunnel unique body.")).not.toBeInTheDocument();
  });

  it("clears transient inspection state when the Run identity changes", async () => {
    const user = userEvent.setup();
    const first = readyDeck(runRecord({
      progress: progress({ current_scene_id: "scene:tunnel" }),
    }));
    const second = readyDeck(runRecord({
      run_id: OTHER_RUN_ID,
      progress: progress({ current_scene_id: "scene:courtyard" }),
    }));
    function SwitchHarness() {
      const [deck, setDeck] = useState(first);
      const [mutationStatus, setMutationStatus] = useState<RunbookMutationStatus>("idle");
      return (
        <>
          <button type="button" onClick={() => setDeck(second)}>Switch run</button>
          <PlayCurrentMomentCockpit
            deck={deck}
            mutationStatus={mutationStatus}
            onMutationStatus={setMutationStatus}
            onAuthoritativeRun={() => undefined}
          />
        </>
      );
    }
    render(<SwitchHarness />);
    await user.click(screen.getByRole("button", { name: /North Gate/ }));
    expect(screen.getByTestId("play-workspace-inspect")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Switch run" }));
    expect(screen.queryByTestId("play-workspace-inspect")).not.toBeInTheDocument();
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Courtyard unique body.");
  });

  it("shows a truthful empty Scene outline", () => {
    render(<Harness markdown={EMPTY_BEAT_MARKDOWN} />);
    expect(screen.getByRole("navigation", { name: "Contents" })).toHaveTextContent("No scenes");
    expect(screen.getByTestId("play-scenes-empty")).toHaveTextContent(
      "No authored Scenes in this Beat.",
    );
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });
});

function breachProgress(overrides: Partial<PlayRunProgress> = {}): PlayRunProgress {
  return progress({
    current_beat_id: "beat:hold-breach",
    current_scene_id: "scene:north-gate",
    ...overrides,
  });
}

function breachRun(overrides: Partial<PlayRunRecord> = {}): PlayRunRecord {
  const { progress: progressOverride, ...rest } = overrides;
  return runRecord({
    ...rest,
    progress: breachProgress(progressOverride),
  });
}

function readyBreachDeck(run: PlayRunRecord = breachRun()) {
  const admitted = admitNativeRunbook({
    run: { ...run, run_id: run.run_id },
    manifest: { ...breachDogfoodManifestV2(run), run_id: run.run_id },
    committed: {
      schema_version: "dmb_workspace_committed_revision_v1",
      document_id: run.playable_artifact_id,
      kind: "runbook",
      campaign_id: "longmont-c2",
      title: "Breach Dogfood Runbook",
      status: "active",
      object_revision: run.playable_revision,
      work_revision_id: "11111111-1111-4111-8111-111111111111",
      revision_n: run.playable_revision,
      markdown: BREACH_DOGFOOD_RUNBOOK_MARKDOWN,
      content_sha256: run.playable_content_sha256,
      has_divergent_working_copy: false,
      target_relpath: null,
    },
  });
  if (admitted.status !== "ready") throw new Error(`expected ready, got ${admitted.status}`);
  if (admitted.grammar !== "v2") throw new Error("expected v2");
  return admitted;
}

function BreachHarness({ initialRun = breachRun() }: { initialRun?: PlayRunRecord }) {
  const [deck, setDeck] = useState(() => readyBreachDeck(initialRun));
  const [mutationStatus, setMutationStatus] = useState<RunbookMutationStatus>("idle");
  return (
    <PlayCurrentMomentCockpit
      deck={deck}
      mutationStatus={mutationStatus}
      onMutationStatus={setMutationStatus}
      onAuthoritativeRun={(run) =>
        setDeck((current) => overlayRuntimeOnV2Ready(current, run) ?? current)
      }
    />
  );
}

describe("PlayCurrentMomentCockpit Decision interaction", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders the North Gate Decision inside the Scene board, not a rail", () => {
    render(<BreachHarness />);
    openRunRecord();
    const board = screen.getByTestId("play-workspace-current");
    const decision = screen.getByTestId("play-decision");
    expect(board).toContainElement(decision);
    expect(screen.getByTestId("play-central-workspace")).toContainElement(decision);
    expect(screen.getByTestId("play-beat-context")).not.toContainElement(decision);
    expect(screen.getByTestId("play-at-a-glance")).not.toContainElement(decision);
    expect(screen.getByTestId("play-at-a-glance")).toHaveTextContent("Current Run state");
    expect(screen.getByRole("heading", { name: "North Gate" })).toBeInTheDocument();
    expect(screen.getByTestId("play-decision-prompt")).toHaveTextContent(
      "What do they do with the surviving brood?",
    );
    expect(screen.getByRole("radio", { name: "Follow it" })).not.toBeChecked();
    expect(screen.getByRole("radio", { name: "Seal the breach" })).not.toBeChecked();
    expect(screen.queryByTestId("play-decision-consequence")).not.toBeInTheDocument();
    expect(screen.queryByTestId("play-decision-clear")).not.toBeInTheDocument();
  });

  it("projects saved choices and Scene notes into Recorded outcomes without writing progress", () => {
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({
            selections: { "choice:surviving-brood": "option:follow-brood" },
            notes_by_element_id: { "scene:north-gate": "The defenders are short on rope." },
          }),
        })}
      />,
    );
    openRunRecord();

    const outcomes = screen.getByTestId("play-at-a-glance");
    expect(outcomes).toHaveTextContent("Saved choices & notes");
    expect(outcomes).toHaveTextContent("What do they do with the surviving brood?");
    expect(outcomes).toHaveTextContent("Follow it");
    expect(outcomes).toHaveTextContent("The defenders are short on rope.");
    expect(outcomes).toHaveTextContent("Current Run state");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("does not project the North Gate Decision when no Scene is current", () => {
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({ current_scene_id: null }),
        })}
      />,
    );
    expect(screen.getByTestId("play-workspace-beat-only")).toBeInTheDocument();
    expect(screen.queryByTestId("play-decision")).not.toBeInTheDocument();
  });

  it("does not project the North Gate Decision when another Scene is current", () => {
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({ current_scene_id: "scene:tunnel-pursuit" }),
        })}
      />,
    );
    expect(screen.getByTestId("play-workspace-current")).toHaveTextContent("Tunnel Pursuit");
    expect(screen.queryByTestId("play-decision")).not.toBeInTheDocument();
  });

  it("records an outcome and follows its destination with separate scoped progress writes", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockResolvedValue(
      breachRun({
        run_revision: 5,
        progress: breachProgress({
          resolved_beat_ids: ["beat:hold-breach"],
          selections: { "choice:keep": "option:keep", "choice:surviving-brood": "option:follow-brood" },
          notes_by_element_id: { "scene:north-gate": "keep me" },
        }),
      }),
    );
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({
            resolved_beat_ids: ["beat:hold-breach"],
            selections: { "choice:keep": "option:keep" },
            notes_by_element_id: { "scene:north-gate": "keep me" },
          }),
        })}
      />,
    );
    expect(screen.getByRole("radio", { name: "Follow it" })).not.toBeChecked();
    await user.click(screen.getByRole("radio", { name: "Follow it" }));
    await waitFor(() => expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(vi.mocked(liveApi.putPlayRunProgress).mock.calls[0]?.[1]).toEqual({
      expected_run_revision: 4,
      progress: expect.objectContaining({
        current_beat_id: "beat:hold-breach",
        current_scene_id: "scene:north-gate",
        resolved_beat_ids: ["beat:hold-breach"],
        selections: { "choice:keep": "option:keep", "choice:surviving-brood": "option:follow-brood" },
        notes_by_element_id: { "scene:north-gate": "keep me" },
      }),
    });
    expect(await screen.findByRole("radio", { name: "Follow it" })).toBeChecked();
    expect(screen.getByTestId("play-decision-consequence")).toHaveTextContent(
      "The party pursues the retreating creatures into the lower tunnels before reinforcements arrive.",
    );
    expect(screen.getByTestId("play-decision-relevance")).toHaveTextContent("Tunnel Pursuit — emphasized");
    expect(screen.getByTestId("play-decision-relevance")).toHaveTextContent("Lower Tunnels — emphasized");
    expect(screen.getByRole("navigation", { name: "Contents" }).querySelector('[data-current="true"]')).toHaveTextContent("North Gate");
    expect(screen.getByRole("heading", { name: "North Gate" })).toBeInTheDocument();
    vi.mocked(liveApi.putPlayRunProgress).mockResolvedValue(breachRun({
      run_revision: 6,
      progress: breachProgress({
        current_beat_id: "beat:hold-breach", current_scene_id: "scene:tunnel-pursuit",
        resolved_beat_ids: ["beat:hold-breach"],
        selections: { "choice:keep": "option:keep", "choice:surviving-brood": "option:follow-brood" },
        notes_by_element_id: { "scene:north-gate": "keep me" },
      }),
    }));
    await user.click(screen.getByRole("button", { name: "Continue to Tunnel Pursuit" }));
    expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(2);
    expect(vi.mocked(liveApi.putPlayRunProgress).mock.calls[1]?.[1]).toEqual({
      expected_run_revision: 5,
      progress: expect.objectContaining({
        current_beat_id: "beat:hold-breach", current_scene_id: "scene:tunnel-pursuit",
        resolved_beat_ids: ["beat:hold-breach"],
        selections: { "choice:keep": "option:keep", "choice:surviving-brood": "option:follow-brood" },
        notes_by_element_id: { "scene:north-gate": "keep me" },
      }),
    });
    const destination = await screen.findByRole("heading", { name: "Tunnel Pursuit" });
    await waitFor(() => expect(destination).toHaveFocus());
  });

  it("resolves selected branches once and skips unchanged edges during note edits", () => {
    const progress = breachProgress({ selections: { "choice:surviving-brood": "option:follow-brood" } });
    const deck = { ...readyBreachDeck(breachRun({ progress })), run: worldRunRecord({ progress }) };
    const read = vi.fn();
    deck.manifest.edges = deck.manifest.edges.map(edge => ({
      ...edge, get option_id() { read(); return edge.option_id; },
    }));
    render(<PlayCurrentMomentCockpit deck={deck} mutationStatus="idle"
      onMutationStatus={vi.fn()} onAuthoritativeRun={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Continue to Tunnel Pursuit" })).toBeVisible();
    expect(read).toHaveBeenCalledTimes(deck.manifest.edges.length);
    read.mockClear();
    fireEvent.change(sceneNoteField(), { target: { value: "Watch the gate" } });
    expect(read).not.toHaveBeenCalled();
  });

  it("keeps an inspected outcome read-only and follows it through the World progress writer from the current card", async () => {
    const user = userEvent.setup();
    const selections = { "choice:surviving-brood": "option:follow-brood" };
    const selectedProgress = breachProgress({ selections });
    const run = worldRunRecord({ progress: selectedProgress });
    const deck = { ...readyBreachDeck(breachRun({progress: selectedProgress})), run };
    const updated = worldRunRecord({ run_revision: 5, progress: breachProgress({
      current_scene_id: "scene:tunnel-pursuit", selections,
    }) });
    vi.mocked(liveApi.putWorldPlayRunProgress).mockResolvedValue(updated);
    const onAuthoritativeRun = vi.fn();
    const cockpit = (currentDeck: typeof deck) => <PlayCurrentMomentCockpit deck={currentDeck} mutationStatus="idle"
      onMutationStatus={vi.fn()} onAuthoritativeRun={onAuthoritativeRun} />;
    const view = render(cockpit({ ...readyBreachDeck(breachRun({progress: updated.progress})), run: updated }));
    const contents = within(screen.getByRole("navigation", {name: "Contents"}));
    await user.click(contents.getByRole("button", {name: /North Gate/}));
    const inspection = screen.getByTestId("play-workspace-inspect");
    expect(within(inspection).getByTestId("play-decision-relevance")).toHaveTextContent("Tunnel Pursuit");
    expect(within(inspection).queryByRole("button", {name: /Continue to/})).not.toBeInTheDocument();
    expect(liveApi.putWorldPlayRunProgress).not.toHaveBeenCalled();
    view.unmount();
    render(cockpit(deck));
    await user.click(screen.getByRole("button", {name: "Continue to Tunnel Pursuit"}));
    expect(liveApi.putWorldPlayRunProgress).toHaveBeenCalledExactlyOnceWith(run.run_id, run.world_id, {
      expected_run_revision: run.run_revision,
      progress: expect.objectContaining({ current_beat_id: "beat:hold-breach", current_scene_id: "scene:tunnel-pursuit", selections }),
    });
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    await waitFor(() => expect(onAuthoritativeRun).toHaveBeenCalledWith(updated, null));
  });

  it("does not show Follow as selected while the write is in flight", async () => {
    const user = userEvent.setup();
    let resolvePut: (run: PlayRunRecord) => void = () => undefined;
    vi.mocked(liveApi.putPlayRunProgress).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolvePut = resolve;
        }),
    );
    render(<BreachHarness />);
    await user.click(screen.getByRole("radio", { name: "Follow it" }));
    expect(await screen.findByTestId("play-saving")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Follow it" })).not.toBeChecked();
    expect(screen.queryByTestId("play-decision-consequence")).not.toBeInTheDocument();
    resolvePut(
      breachRun({
        run_revision: 5,
        progress: breachProgress({
          selections: { "choice:surviving-brood": "option:follow-brood" },
        }),
      }),
    );
    expect(await screen.findByRole("radio", { name: "Follow it" })).toBeChecked();
  });

  it("changes to Seal with one CAS and keeps Lower Tunnels as default", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockResolvedValue(
      breachRun({
        run_revision: 6,
        progress: breachProgress({
          selections: { "choice:surviving-brood": "option:seal-breach" },
        }),
      }),
    );
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({
            selections: { "choice:surviving-brood": "option:follow-brood" },
          }),
        })}
      />,
    );
    expect(screen.getByRole("radio", { name: "Follow it" })).toBeChecked();
    await user.click(screen.getByRole("radio", { name: "Seal the breach" }));
    await waitFor(() => expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(vi.mocked(liveApi.putPlayRunProgress).mock.calls[0]?.[1]).toEqual({
      expected_run_revision: 4,
      progress: expect.objectContaining({
        current_beat_id: "beat:hold-breach",
        current_scene_id: "scene:north-gate",
        selections: { "choice:surviving-brood": "option:seal-breach" },
      }),
    });
    expect(await screen.findByRole("radio", { name: "Seal the breach" })).toBeChecked();
    expect(screen.getByRole("radio", { name: "Follow it" })).not.toBeChecked();
    expect(screen.getByTestId("play-decision-consequence")).toHaveTextContent(
      "The immediate breach is contained, but the surviving creatures remain somewhere below.",
    );
    expect(screen.getByTestId("play-decision-relevance")).toHaveTextContent("Tunnel Pursuit — de-emphasized");
    expect(screen.getByTestId("play-decision-relevance")).toHaveTextContent("Lower Tunnels — default");
    expect(screen.queryByRole("button", { name: "Continue to Tunnel Pursuit" })).not.toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Contents" }).querySelector('[data-current="true"]')).toHaveTextContent("North Gate");
  });

  it("clears only this Decision key and removes consequence", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockResolvedValue(
      breachRun({
        run_revision: 7,
        progress: breachProgress({
          selections: { "choice:keep": "option:keep" },
        }),
      }),
    );
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({
            selections: { "choice:keep": "option:keep", "choice:surviving-brood": "option:seal-breach" },
          }),
        })}
      />,
    );
    await user.click(screen.getByTestId("play-decision-clear"));
    await waitFor(() => expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1));
    expect(vi.mocked(liveApi.putPlayRunProgress).mock.calls[0]?.[1]).toEqual({
      expected_run_revision: 4,
      progress: expect.objectContaining({
        current_beat_id: "beat:hold-breach",
        current_scene_id: "scene:north-gate",
        selections: { "choice:keep": "option:keep" },
      }),
    });
    expect(await screen.findByRole("radio", { name: "Seal the breach" })).not.toBeChecked();
    expect(screen.queryByTestId("play-decision-consequence")).not.toBeInTheDocument();
    expect(screen.queryByTestId("play-decision-relevance")).not.toBeInTheDocument();
  });

  it("does not spend a second CAS when the selected Option is clicked again", async () => {
    const user = userEvent.setup();
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({
            selections: { "choice:surviving-brood": "option:follow-brood" },
          }),
        })}
      />,
    );
    await user.click(screen.getByRole("radio", { name: "Follow it" }));
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("keeps a de-emphasized Tunnel Pursuit Inspectable and Make Current capable", async () => {
    const user = userEvent.setup();
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({
            selections: { "choice:surviving-brood": "option:seal-breach" },
          }),
        })}
      />,
    );
    const inspect = screen.getByRole("button", { name: /Tunnel Pursuit/ });
    expect(inspect).toBeEnabled();
    await user.click(inspect);
    expect(playDetails("play-inspect-scene")).toHaveTextContent(/Viewing: .* · Tunnel Pursuit/);
    expect(screen.getByRole("navigation", { name: "Contents" }).querySelector('[data-current="true"]')).toHaveTextContent("North Gate");
    expect(screen.getByRole("button", { name: "Make Tunnel Pursuit current" })).toBeEnabled();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("returns from inspection to the authoritative North Gate Decision", async () => {
    const user = userEvent.setup();
    render(<BreachHarness />);
    await user.click(screen.getByRole("button", { name: /Tunnel Pursuit/ }));
    await user.click(screen.getByRole("button", { name: "Return to current" }));
    expect(screen.getByTestId("play-workspace-current")).toContainElement(
      screen.getByTestId("play-decision"),
    );
    expect(screen.getByRole("heading", { name: "North Gate" })).toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("collapses supporting chrome without writing Runtime or hiding the Scene Decision", async () => {
    const user = userEvent.setup();
    render(<BreachHarness />);
    await user.click(screen.getByTestId("play-beat-context-toggle"));
    openRunRecord();
    await user.click(screen.getByTestId("play-at-a-glance-toggle"));
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-beat-collapsed", "true");
    expect(screen.getByTestId("play-cockpit-shell")).toHaveAttribute("data-glance-collapsed", "true");
    expect(screen.getByTestId("play-workspace-current")).toContainElement(
      screen.getByTestId("play-decision"),
    );
    expect(screen.getByRole("radio", { name: "Follow it" })).toBeEnabled();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("restores selected Option and re-derived relevance from persisted Runtime", () => {
    render(
      <BreachHarness
        initialRun={breachRun({
          progress: breachProgress({
            selections: { "choice:surviving-brood": "option:follow-brood" },
          }),
        })}
      />,
    );
    expect(screen.getByRole("radio", { name: "Follow it" })).toBeChecked();
    expect(screen.getByTestId("play-decision-relevance")).toHaveTextContent("Tunnel Pursuit — emphasized");
    expect(screen.getByTestId("play-decision-relevance")).toHaveTextContent("Lower Tunnels — emphasized");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
  });

  it("exact-rereads a 409 Decision write and does not retry or claim the selection", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockRejectedValue(new LiveApiError("CAS conflict", 409));
    vi.mocked(liveApi.getPlayRun).mockResolvedValue(breachRun({ run_revision: 9 }));
    render(<BreachHarness />);
    await user.click(screen.getByRole("radio", { name: "Follow it" }));
    expect(await screen.findByTestId("play-cas-conflict")).toBeInTheDocument();
    expect(screen.queryByTestId("play-progress-rejected")).not.toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1);
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(RUN_ID);
    expect(screen.getByRole("radio", { name: "Follow it" })).not.toBeChecked();
  });

  it("locks unknown when a 409 reread fails", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockRejectedValue(new LiveApiError("CAS conflict", 409));
    vi.mocked(liveApi.getPlayRun).mockRejectedValue(new Error("reread failed"));
    render(<BreachHarness />);
    await user.click(screen.getByRole("radio", { name: "Follow it" }));
    expect(await screen.findByTestId("play-unknown-outcome")).toHaveTextContent(
      "The exact Run could not be reloaded",
    );
    expect(screen.queryByTestId("play-cas-conflict")).not.toBeInTheDocument();
    expect(screen.getByTestId("play-unknown-outcome")).not.toHaveTextContent("Reloaded the exact Run");
    expect(screen.getByRole("radio", { name: "Follow it" })).toBeDisabled();
  });

  it("exact-rereads a 422 Decision write as rejection, not conflict", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockRejectedValue(new LiveApiError("invalid option", 422));
    vi.mocked(liveApi.getPlayRun).mockResolvedValue(breachRun({ run_revision: 4 }));
    render(<BreachHarness />);
    await user.click(screen.getByRole("radio", { name: "Follow it" }));
    expect(await screen.findByTestId("play-progress-rejected")).toHaveTextContent("Reloaded the exact Run");
    expect(screen.queryByTestId("play-cas-conflict")).not.toBeInTheDocument();
    expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1);
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(RUN_ID);
    expect(screen.getByRole("radio", { name: "Follow it" })).not.toBeChecked();
    expect(screen.getByRole("radio", { name: "Follow it" })).toBeEnabled();
  });

  it("does not claim reload when a 422 reread fails", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockRejectedValue(new LiveApiError("invalid option", 422));
    vi.mocked(liveApi.getPlayRun).mockRejectedValue(new Error("reread failed"));
    render(<BreachHarness />);
    await user.click(screen.getByRole("radio", { name: "Follow it" }));
    expect(await screen.findByTestId("play-unknown-outcome")).not.toHaveTextContent(
      "Reloaded the exact Run",
    );
    expect(screen.queryByTestId("play-progress-rejected")).not.toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Follow it" })).toBeDisabled();
  });

  it("exact-rereads an unknown Decision outcome and does not blind retry", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.putPlayRunProgress).mockRejectedValue(new Error("network down"));
    vi.mocked(liveApi.getPlayRun).mockResolvedValue(breachRun());
    render(<BreachHarness />);
    await user.click(screen.getByRole("radio", { name: "Follow it" }));
    expect(await screen.findByTestId("play-unknown-outcome")).toHaveTextContent(
      "Reloaded the exact Run before further mutation",
    );
    expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1);
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(RUN_ID);
    expect(screen.getByRole("radio", { name: "Follow it" })).not.toBeChecked();
  });

  it("ignores a stale Decision write after the Run identity changes", async () => {
    const user = userEvent.setup();
    let resolvePut: (run: PlayRunRecord) => void = () => undefined;
    vi.mocked(liveApi.putPlayRunProgress).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolvePut = resolve;
        }),
    );
    const first = readyBreachDeck(breachRun());
    const second = readyBreachDeck(breachRun({
      run_id: OTHER_RUN_ID,
      progress: breachProgress({ current_scene_id: "scene:tunnel-pursuit" }),
    }));
    function SwitchHarness() {
      const [deck, setDeck] = useState(first);
      const [mutationStatus, setMutationStatus] = useState<RunbookMutationStatus>("idle");
      return (
        <>
          <button type="button" onClick={() => setDeck(second)}>Switch run</button>
          <PlayCurrentMomentCockpit
            deck={deck}
            mutationStatus={mutationStatus}
            onMutationStatus={setMutationStatus}
            onAuthoritativeRun={(run) =>
              setDeck((current) => overlayRuntimeOnV2Ready(current, run) ?? current)
            }
          />
        </>
      );
    }
    render(<SwitchHarness />);
    await user.click(screen.getByRole("radio", { name: "Follow it" }));
    await user.click(screen.getByRole("button", { name: "Switch run" }));
    resolvePut(
      breachRun({
        run_revision: 5,
        progress: breachProgress({
          selections: { "choice:surviving-brood": "option:follow-brood" },
        }),
      }),
    );
    expect(await screen.findByTestId("play-workspace-current")).toHaveTextContent("Tunnel Pursuit");
    expect(screen.queryByRole("radio", { name: "Follow it" })).not.toBeInTheDocument();
    expect(screen.queryByTestId("play-decision-consequence")).not.toBeInTheDocument();
  });
});


it("clears the note gate when the current moment changes from a scene to a beat only", async () => {
  const notify = vi.fn();
  const props = { mutationStatus: "idle" as const, onMutationStatus: vi.fn(), onAuthoritativeRun: vi.fn(), onNoteUnsubmittedChange: notify };
  const { rerender } = render(<PlayCurrentMomentCockpit {...props} deck={readyWorldDeck(currentWorldRun())} />);
  await waitFor(() => expect(notify).toHaveBeenLastCalledWith(false));
  rerender(<PlayCurrentMomentCockpit {...props} deck={readyWorldDeck(currentWorldRun({ current_scene_id: null }))} />);
  await waitFor(() => expect(notify).toHaveBeenLastCalledWith(false));
});
