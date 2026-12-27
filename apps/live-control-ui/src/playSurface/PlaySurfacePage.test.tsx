import {observeDocumentReceipt,playFieldKey} from "../agentInteraction/documentReceipt";
import * as evidenceApi from "./review/sessionEvidenceApi";
import {StrictMode,useSyncExternalStore} from 'react';
import {TourNavigationRegistry,TourNavigationProvider,TourNavigationActions,useTourNavigationOwner,type NavigationScope} from '../guidedTour/Navigation';
import * as trashApi from "../workspaceLifecycle/workspaceTrashApi";
import { WorkspacePrimaryNavigation } from "../chrome/WorkspacePrimaryNavigation";
import {getAppLocationSnapshot,subscribeAppLocation} from '../chrome/appNavigation';
import {useCombatProjection} from '../combat/combatProjection';
import {runPins} from '../guidedTour/ownerPins';
import { AgentInteractionProvider } from "../agentInteraction/AgentInteractionProvider";
import { LegacyProjectionHostAdapter } from "../planSurface/projection/LegacyProjectionHostAdapter";
import { createHash, webcrypto } from "node:crypto";
import { getWorldPlayRunContent, putWorldPlayRunContentCommand } from "../api/playRunContentApi";
import type { PlayRunContent } from "./playRunContentTypes";
import { usePublishWorldPlayConversation } from "../agentInteraction/WorldAgentConversation";
import { within, act, fireEvent, render as rtlRender, screen, waitFor, type RenderOptions } from "@testing-library/react";
import type { ReactElement } from "react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  getPlayActiveRun,
  getWorldPlayActiveRun,
  getPlayRun,
  getCommittedWorkspaceRevision,
  getWorldOwnedPlanCommittedRevision,
  getWorldOwnedRunbookCommittedRevision,
  getWorldPlayRun,
  getWorldPlayRunOpening,
  type WorldPlayRunOpening,
  listPlayRuns,
  getGuestExamplePlan,
  listWorldPlayRuns,
  getWorldOwnedPlanSnapshot,
  listWorldOwnedPlans,
  listWorldOwnedRunbooks,
  putPlayActiveRun,
  putWorldPlayActiveRun,
  putWorldPlayRunProgress,
  putWorldPlayRunRebase,
} from "../api/liveApi";
import { LiveApiError } from "../api/liveApi";
import type { WorldOwnedCommittedRevisionV2, WorldOwnedRunbookCommittedRevisionV2, WorldPlayRunRecordV2 } from "../api/types";
import { PlaySurfacePage } from "./PlaySurfacePage.testHost";
import * as guestBuildSession from "../guestWorld/guestBuildSession";
import { SurfaceContextHost, SurfaceContextProvider } from "../surfaceInteraction/contextHost";

// Read retained source/context through the same More action used by the UI.
function playDetails(testId: string) {
  if (!screen.queryByTestId(testId)) {
    const more = screen.getByRole("button", { name: "More Play controls" });
    if (more.getAttribute("aria-expanded") === "false") fireEvent.click(more);
  }
  return screen.getByTestId(testId);
}

function render(ui: ReactElement, options?: Omit<RenderOptions, "wrapper">) {
  return rtlRender(ui, { ...options, wrapper: ({ children }) => <AgentInteractionProvider><SurfaceContextProvider><SurfaceContextHost />{children}<LegacyProjectionHostAdapter /></SurfaceContextProvider></AgentInteractionProvider> });
}

vi.mock('../combat/combatProjection',async original=>{const actual=await original<typeof import('../combat/combatProjection')>();return {...actual,useCombatProjection:vi.fn(actual.useCombatProjection)};});
vi.mock("../api/playRunContentApi", () => ({ getWorldPlayRunContent: vi.fn(), getWorldPlayRunContentCommand: vi.fn(), putWorldPlayRunContentCommand: vi.fn() }));
vi.mock("../agentInteraction/WorldAgentConversation", async original => ({
  ...await original<typeof import("../agentInteraction/WorldAgentConversation")>(), usePublishWorldPlayConversation: vi.fn(),
}));
const selectedWorldHarness = vi.hoisted(() => ({ worldId: "world-b", legacy: false }));

vi.mock("../api/liveApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/liveApi")>()),
  getRulesCatalog: vi.fn().mockResolvedValue({ schema: "dmb_rules_catalog_v1", sources: [] }),
  getPlayActiveRun: vi.fn(),
  getWorldPlayActiveRun: vi.fn(),
  getPlayRun: vi.fn(),
  getPlayRunReferenceManifest: vi.fn(),
  getCommittedWorkspaceRevision: vi.fn(),
  getWorldOwnedPlanCommittedRevision: vi.fn(),
  listPlayRuns: vi.fn(),
  getWorldOwnedRunbookCommittedRevision: vi.fn(),
  getWorldPlayRun: vi.fn(),
  getWorldPlayRunOpening: vi.fn(),
  getGuestExamplePlan: vi.fn(),
  listWorldPlayRuns: vi.fn(),
  getWorldOwnedPlanSnapshot: vi.fn(),
  listWorldOwnedPlans: vi.fn(),
  listWorldOwnedRunbooks: vi.fn(),
  putWorldPlayRunRebase: vi.fn(),
  putPlayActiveRun: vi.fn(),
  putWorldPlayActiveRun: vi.fn(),
  putWorldPlayRunProgress: vi.fn(),
}));
vi.mock("../selectedWorld/SelectedWorldContext", async importOriginal => ({
  ...await importOriginal<typeof import("../selectedWorld/SelectedWorldContext")>(),
  useSelectedWorld: () => selectedWorldHarness.legacy ? {kind:"legacy"} : ({
    kind: "managed",
    worldId: selectedWorldHarness.worldId,
    name: `World ${selectedWorldHarness.worldId}`,
    documentId: null,
  }),
}));
vi.mock("../chrome/CompactAppNavigation", () => ({ CompactAppNavigation: () => null }));
vi.mock("../chrome/AppChrome", () => ({ AppChrome: ({ children }: { children: React.ReactNode }) => <div>{children}</div> }));
vi.mock("../agentInteraction/usePublishAgentSurfaceContext", () => ({ usePublishAgentSurfaceContext: () => undefined }));

vi.mock("./review/sessionReviewApi",()=>({readSessionReview:vi.fn().mockResolvedValue({review:null})}));
vi.mock("../shared/SurfaceWorldPicker", () => ({SurfaceWorldPicker: () => <div>Choose your World</div>}));
vi.mock("../combat/runEncountersApi", async original => ({
  ...await original<typeof import("../combat/runEncountersApi")>(),
  previewSession: async (_world: string, source: object) => ({
    request: { ...source, schema_version: "dmb_world_session_create_v1", entry_scene_id: null, encounters: [] },
    scenes: [], excluded_orphan_count: 0,
  }),
}));


const runId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const secondRunId = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee";
const artifactId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
const workRevisionId = "cccccccc-cccc-4ccc-8ccc-cccccccccccc";
const newerWorkRevisionId = "dddddddd-dddd-4ddd-8ddd-dddddddddddd";
const worldPlayableMarkdown = [
  "<!-- dmb-playable-element:v2 kind=beat id=beat:approach -->",
  "## Approach", "", "The wardens wait.", "",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->",
  "### Gate", "", "A held north gate.", "",
].join("\n");

const shaA = createHash("sha256").update(worldPlayableMarkdown).digest("hex");
const shaB = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";

function worldActiveRun(run: string | null = runId, worldId = "world-b") {
  return {
    schema_version: "dmb_world_play_active_run_v2" as const,
    world_id: worldId,
    run_id: run,
    selected_at: run === null ? null : "2026-10-06T00:00:00Z",
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}

function worldRun(overrides: Partial<WorldPlayRunRecordV2> = {}): WorldPlayRunRecordV2 {
  return {
    schema_version: "dmb_world_play_run_record_v2",
    run_id: runId,
    world_id: "world-b",
    playable_artifact_id: artifactId,
    playable_revision: 1,
    playable_work_revision_id: workRevisionId,
    playable_content_sha256: shaA,
    run_revision: 1,
    created_at: "2026-09-30T00:00:00Z",
    updated_at: "2026-09-30T00:00:00Z",
    progress: {
      current_scene_id: "scene:gate",
      current_beat_id: "beat:approach",
      resolved_beat_ids: [],
      selections: {},
      notes_by_element_id: {},
    },
    ...overrides,
  };
}

function worldCommitted(
  overrides: Partial<WorldOwnedRunbookCommittedRevisionV2> = {},
): WorldOwnedRunbookCommittedRevisionV2 {
  return {
    schema_version: "dmb_workspace_committed_revision_v2",
    scope_mode: "world",
    world_id: "world-b",
    document_id: artifactId,
    kind: "runbook",
    campaign_id: null,
    title: "North Gate",
    status: "active",
    object_revision: 1,
    work_revision_id: workRevisionId,
    revision_n: 1,
    markdown: worldPlayableMarkdown,
    content_sha256: shaA,
    has_divergent_working_copy: false,
    target_relpath: null,
    ...overrides,
  };
}

const manifestFixture = vi.fn<(id: string, world: string) => Promise<WorldPlayRunOpening["manifest"]>>();
function mockOpening(source_kind: WorldPlayRunOpening["source_kind"]) {
  vi.mocked(getWorldPlayRunOpening).mockImplementation(async (id, world) => ({
    source_kind,
    run: await getWorldPlayRun(id, world),
    manifest: await manifestFixture(id, world),
  }));
}
beforeEach(() => mockOpening("runbook"));

function mockReadyWorldRuns(runIds: string[] = [runId]) {
  vi.mocked(listWorldPlayRuns).mockResolvedValue({
    schema_version: "dmb_world_play_runs_list_v2",
    records: runIds.map((selectedRunId) => worldRun({ run_id: selectedRunId })),
  });
  vi.mocked(getWorldPlayRun).mockImplementation(async (selectedRunId) => worldRun({ run_id: selectedRunId }));
  manifestFixture.mockImplementation(async (selectedRunId) => ({
    schema_version: "dmb_play_run_reference_manifest_v2",
    run_id: selectedRunId,
    playable_artifact_id: artifactId,
    playable_revision: 1,
    playable_content_sha256: shaA,
    beats: [{ beat_id: "beat:approach" }],
      scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }],
      choices: [], options: [], edges: [],
    sealed_at: "2026-09-30T00:00:00Z",
  }));
  vi.mocked(getWorldOwnedRunbookCommittedRevision).mockResolvedValue(
    worldCommitted({ markdown: worldPlayableMarkdown }),
  );
}

describe("Play selected-World admission", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
    vi.stubGlobal("crypto", webcrypto);
    vi.mocked(getWorldPlayRunContent).mockImplementation(async (id, world) => {
      const result = vi.mocked(getWorldPlayRun).mock.results.at(-1);
      const run = result?.type === "return" ? await result.value : worldRun({ run_id: id, world_id: world });
      return { schema_version: "dmb_world_play_run_content_v1", world_id: world, run_id: id,
        origin: { playable_artifact_id: run.playable_artifact_id, playable_revision: run.playable_revision,
          playable_work_revision_id: run.playable_work_revision_id, playable_content_sha256: run.playable_content_sha256 },
        source: "pinned", edition_revision: 0, edition_revision_id: null, markdown: worldPlayableMarkdown,
        content_sha256: run.playable_content_sha256, structure_sha256: shaA,
        committed_at: "2026-10-18T00:00:00Z", observed_run_revision: run.run_revision };
    });
    vi.mocked(getWorldOwnedPlanSnapshot).mockRejectedValue(new Error("Plan unavailable"));
    vi.mocked(listWorldOwnedPlans).mockResolvedValue({ schema_version: "dmb_workspace_document_registry_v2", scope_mode: "world", world_id: "world-b", records: [] });
    vi.mocked(listWorldOwnedRunbooks).mockResolvedValue({ schema_version: "dmb_world_owned_runbooks_list_v2", scope_mode: "world", world_id: "world-b", records: [] });
    selectedWorldHarness.worldId = "world-b";
    selectedWorldHarness.legacy = false;
    vi.mocked(getWorldOwnedPlanCommittedRevision).mockRejectedValue(new LiveApiError("Plan revision not found", 404));
    vi.mocked(listPlayRuns).mockResolvedValue({ records: [] } as Awaited<ReturnType<typeof listPlayRuns>>);
    vi.mocked(listWorldPlayRuns).mockResolvedValue({
      schema_version: "dmb_world_play_runs_list_v2",
      records: [],
    });
    window.history.replaceState({}, "", `/play?world=world-b&run=${runId}`);
  });


  it.each(['same-surface','cross-surface'])('opens an admitted bound Run for %s guided inspection without persisting active selection',async route=>{
    mockReadyWorldRuns([runId]);
    const pins=runPins(worldRun()),scope:NavigationScope={worldId:'world-b',walkthroughId:'guided-run',epoch:0,step:'progress',index:8,bindings:{plan:pins.parent,run:pins.target}};
    const registry=new TourNavigationRegistry(()=>scope);
    function BuildOwner(){useTourNavigationOwner({worldId:'world-b',surface:'build',objectId:null,inspections:[]});return <p>Source surface</p>;}
    function Routed(){const location=useSyncExternalStore(subscribeAppLocation,getAppLocationSnapshot);return <>{location.startsWith('/build')?<BuildOwner/>:<PlaySurfacePage/>}<TourNavigationActions scope={scope} onOpened={()=>{}}/></>;}
    window.history.replaceState({},'',route==='cross-surface'?'/build?world=world-b':'/play?world=world-b&choose=1');
    render(<TourNavigationProvider registry={registry}><Routed/></TourNavigationProvider>);
    fireEvent.click(await screen.findByRole('button',{name:route==='cross-surface'?'Open Play':'Open the bound run',exact:true}));
    await screen.findByTestId('play-surface-ready');await act(async()=>{await Promise.resolve();});
    expect(new URLSearchParams(window.location.search).get('run')).toBe(runId);
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();expect(putWorldPlayRunProgress).not.toHaveBeenCalled();
    // Admission consumes only this read-only inspection intent. Explicit ordinary Load retains its normal semantics.
    act(() => { window.history.pushState({}, '', '/play?world=world-b&choose=1&plan=' + artifactId); window.dispatchEvent(new PopStateEvent('popstate')); });
    fireEvent.click(await screen.findByTestId(`play-session-${runId}`));
    await waitFor(()=>expect(putWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith('world-b',runId));
  });
  it("opens the exact bound run through guided recovery even when another run is newer", async () => {
    mockReadyWorldRuns([runId, secondRunId]);
    const pins = runPins(worldRun());
    const scope: NavigationScope = {
      worldId: "world-b", walkthroughId: "guided-recovery", epoch: 0, step: "recovery", index: 10,
      bindings: { plan: pins.parent, run: pins.target },
    };
    vi.mocked(listWorldPlayRuns).mockResolvedValue({
      schema_version: "dmb_world_play_runs_list_v2",
      ended_run_ids: [runId],
      records: [worldRun(), worldRun({ run_id: secondRunId, updated_at: "2026-10-18T18:10:00Z" })],
    });
    render(<TourNavigationProvider registry={new TourNavigationRegistry(() => scope)}>
      <PlaySurfacePage /><TourNavigationActions scope={scope} onOpened={() => {}} />
    </TourNavigationProvider>);
    fireEvent.click(await screen.findByRole("button", { name: "Open saved Run recovery" }));

    const reflections = await screen.findByRole("link", { name: /Session reflections/ });
    const params = new URL((reflections as HTMLAnchorElement).href).searchParams;
    expect(params.get("run")).toBe(runId);
    expect(params.get("review")).toBe("1");
    expect(screen.queryByTestId(`play-session-${secondRunId}`)).not.toBeInTheDocument();
    expect(listWorldPlayRuns).toHaveBeenCalledWith("world-b", { artifactId, chooser: true, latestOnly: false, signal: expect.any(AbortSignal) });
  });

  it("reloads older sessions for guided recovery on the same Plan", async () => {
    const url = `/adventure?mode=run&world=world-b&choose=1&plan=${artifactId}`;
    window.history.replaceState({}, "", url);
    const newer = worldRun({ run_id: secondRunId, updated_at: "2026-10-18T18:10:00Z" });
    vi.mocked(listWorldPlayRuns).mockImplementation(async (_, options) => ({
      schema_version: "dmb_world_play_runs_list_v2",
      records: options?.latestOnly ? [newer] : [newer, worldRun()],
    }));
    render(<PlaySurfacePage />);
    expect(await screen.findByTestId(`play-session-${secondRunId}`)).toBeVisible();
    act(() => {
      window.history.pushState({}, "", `${url}&recoveryRun=${runId}`);
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(await screen.findByTestId(`play-session-${runId}`)).toBeVisible();
    expect(vi.mocked(listWorldPlayRuns).mock.calls.map(([, options]) => Boolean(options?.latestOnly)))
      .toEqual([true, false]);
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });

  it("keeps missing guided recovery scoped to the exact run", async () => {
    window.history.replaceState({}, "", `/play?world=world-b&choose=1&plan=${artifactId}&recoveryRun=${runId}`);
    mockReadyWorldRuns([secondRunId]);
    render(<PlaySurfacePage />);

    expect(await screen.findByText("This saved run is unavailable.")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Resume session/ })).not.toBeInTheDocument();
    expect(screen.queryByText("Start this Adventure")).not.toBeInTheDocument();
  });

  it('refuses a rolled-back bound Run on guided route entry before active-selection persistence',async()=>{
    mockReadyWorldRuns([runId]);const pins=runPins(worldRun()),scope:NavigationScope={worldId:'world-b',walkthroughId:'guided-run',epoch:0,step:'progress',index:8,bindings:{plan:pins.parent,run:pins.target}};
    scope.bindings.run={...pins.target,revision:2};
    const registry=new TourNavigationRegistry(()=>scope);registry.beginDestination(scope);
    vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun());
    render(<TourNavigationProvider registry={registry}><PlaySurfacePage/></TourNavigationProvider>);
    await screen.findByText(/bound Run identity, saved preparation or progress baseline is unavailable/);expect(screen.queryByTestId('play-surface-ready')).not.toBeInTheDocument();expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });


  it('opens a newer revision of the same bound Run without persisting active selection',async()=>{
    mockReadyWorldRuns([runId]);const pins=runPins(worldRun()),scope:NavigationScope={worldId:'world-b',walkthroughId:'current-run',epoch:0,step:'progress',index:8,bindings:{plan:pins.parent,run:pins.target}};
    const registry=new TourNavigationRegistry(()=>scope);registry.beginDestination(scope);
    vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun({run_revision:4,progress:{...worldRun().progress,notes_by_element_id:{'scene:gate':'Retained note.'}}}));
    render(<TourNavigationProvider registry={registry}><PlaySurfacePage/><TourNavigationActions scope={scope} onOpened={()=>{}}/></TourNavigationProvider>);
    await screen.findByTestId('play-surface-ready');fireEvent.click(await screen.findByRole('button',{name:'Open current scene notes',exact:true}));
    expect(await screen.findByLabelText('Scene note')).toHaveValue('Retained note.');expect(scope.bindings.run?.revision).toBe(1);expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });
  it.each(['kind','worldId','objectId','revision','revisionId','digest'] as const)('refuses forward Run entry with a mismatched immutable Plan parent %s',async field=>{
    mockReadyWorldRuns([runId]);const pins=runPins(worldRun()),scope:NavigationScope={worldId:'world-b',walkthroughId:'foreign-parent',epoch:0,step:'progress',index:8,bindings:{plan:{...pins.parent,[field]:field==='revision'?2:'changed'} as typeof pins.parent,run:pins.target}};
    const registry=new TourNavigationRegistry(()=>scope);registry.beginDestination(scope);vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun({run_revision:4}));
    render(<TourNavigationProvider registry={registry}><PlaySurfacePage/></TourNavigationProvider>);
    await screen.findByText(/bound Run identity, saved preparation or progress baseline is unavailable/);expect(screen.queryByTestId('play-surface-ready')).not.toBeInTheDocument();expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });
  it('opens guided notes and tables after an ordinary saved note advances the Run',async()=>{
    mockReadyWorldRuns([runId]);const pins=runPins(worldRun());let scope:NavigationScope={worldId:'world-b',walkthroughId:'saved-progress',epoch:0,step:'progress',index:8,bindings:{plan:pins.parent,run:pins.target}};
    let current=worldRun();vi.mocked(getWorldPlayRun).mockImplementation(async()=>current);
    vi.mocked(putWorldPlayRunProgress).mockImplementation(async(_id,_world,request)=>{current={...current,run_revision:current.run_revision+1,progress:request.progress};return current;});
    const registry=new TourNavigationRegistry(()=>scope),opened=vi.fn();
    const view=render(<TourNavigationProvider registry={registry}><PlaySurfacePage/><TourNavigationActions scope={scope} onOpened={opened}/></TourNavigationProvider>);
    await screen.findByTestId('play-surface-ready');fireEvent.click(screen.getByRole('button',{name:/Notes · Gate/}));
    fireEvent.change(screen.getByLabelText('Scene note'),{target:{value:'Saved during the current walkthrough.'}});
    await waitFor(()=>expect(putWorldPlayRunProgress).toHaveBeenCalledOnce());await waitFor(()=>expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.at(-1)?.[0]?.runRevision).toBe(2));
    fireEvent.click(await screen.findByRole('button',{name:'Open current scene notes',exact:true}));await waitFor(()=>expect(opened).toHaveBeenCalledOnce());
    scope={...scope,step:'roll',index:9};view.rerender(<TourNavigationProvider registry={registry}><PlaySurfacePage/><TourNavigationActions scope={scope} onOpened={opened}/></TourNavigationProvider>);
    fireEvent.click(await screen.findByRole('button',{name:'Open prepared tables',exact:true}));await waitFor(()=>expect(opened).toHaveBeenCalledTimes(2));
    expect(scope.bindings.run?.revision).toBe(1);expect(screen.queryByText(/bound saved version is not available/)).not.toBeInTheDocument();expect(putWorldPlayRunProgress).toHaveBeenCalledOnce();
  });
  it('still refuses a current edition that fails ordinary admission on a forward Run revision',async()=>{
    mockReadyWorldRuns([runId]);const pins=runPins(worldRun()),scope:NavigationScope={worldId:'world-b',walkthroughId:'edition',epoch:0,step:'progress',index:8,bindings:{plan:pins.parent,run:pins.target}};
    const registry=new TourNavigationRegistry(()=>scope);registry.beginDestination(scope);
    vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun({run_revision:3}));vi.mocked(getWorldPlayRunContent).mockRejectedValue(new TypeError('Current edition failed admission.'));
    render(<TourNavigationProvider registry={registry}><PlaySurfacePage/></TourNavigationProvider>);
    await screen.findByText('Current edition failed admission.');expect(screen.queryByTestId('play-surface-ready')).not.toBeInTheDocument();expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });
  it.each(['restart','step'])('cancels a delayed routed Run after %s in StrictMode without active writes',async kind=>{
    mockReadyWorldRuns([runId]);const pins=runPins(worldRun());
    let scope:NavigationScope={worldId:'world-b',walkthroughId:'guided-run',epoch:0,step:'progress',index:8,bindings:{plan:pins.parent,run:pins.target}};
    const registry=new TourNavigationRegistry(()=>scope);registry.beginDestination(scope);
    let release!:(value:ReturnType<typeof worldRun>)=>void;const pending=new Promise<ReturnType<typeof worldRun>>(resolve=>{release=resolve;});
    vi.mocked(getWorldPlayRun).mockReturnValue(pending);
    render(<StrictMode><TourNavigationProvider registry={registry}><PlaySurfacePage/></TourNavigationProvider></StrictMode>);
    await waitFor(()=>expect(getWorldPlayRun).toHaveBeenCalled());scope=kind==='restart'?{...scope,walkthroughId:'replacement'}:{...scope,step:'roll',index:9};
    await act(async()=>release(worldRun({run_revision:4})));await screen.findByText(/Guided navigation canceled/);
    expect(screen.queryByTestId('play-surface-ready')).not.toBeInTheDocument();expect(putWorldPlayActiveRun).not.toHaveBeenCalled();expect(putWorldPlayRunProgress).not.toHaveBeenCalled();
  });
  it("opens the shared Rules tool only on request without selecting or changing a Run", async () => {
    const { getRulesCatalog } = await import("../api/liveApi");
    window.history.replaceState({}, "", "/play?world=world-b&choose=1");
    render(<PlaySurfacePage />);
    expect(getRulesCatalog).not.toHaveBeenCalled();
    fireEvent.click(await within(screen.getByTestId("surface-context-host")).findByRole("button", { name: "Toolbox", exact: true }));
    expect(await screen.findByRole("heading", { name: "Adventure Toolbox" })).toBeInTheDocument();
    expect(within(screen.getByRole("navigation", { name: "Toolbox tools" })).queryByRole("button", { name: "Statblocks" })).not.toBeInTheDocument();
    expect(await screen.findByText("No rules source is available.")).toBeInTheDocument();
    expect(getRulesCatalog).toHaveBeenCalledTimes(1);
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
    expect(putWorldPlayRunProgress).not.toHaveBeenCalled();
    expect(putWorldPlayRunContentCommand).not.toHaveBeenCalled();
  });

  it.each(["<!-- dmb-playable-element:v1 kind=scene id=scene:gate -->\n## Gate\n\n<!-- dmb-playable-element:v1 kind=beat id=beat:approach -->\n### Approach\nLegacy scene.\n", "# Unmarked old source\n"])("rejects v1 manifest before publishing content, active-pointer, rebase, progress or Agent publication (%#)", async markdown => {
    vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun());
    vi.mocked(getWorldOwnedRunbookCommittedRevision).mockResolvedValue(worldCommitted({ markdown }));
    manifestFixture.mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v1", run_id: runId, playable_artifact_id: artifactId,
      playable_revision: 1, playable_content_sha256: shaA, sealed_at: "2026-09-30T00:00:00Z",
      elements: [{ kind: "scene", element_id: "scene:gate" }, { kind: "beat", element_id: "beat:approach", scene_id: "scene:gate" }],
    });
    render(<PlaySurfacePage />);
    expect(await screen.findByTestId("play-status-unsupported_playable")).toHaveTextContent("Play requires v2 markers");
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
    expect(vi.mocked(getWorldPlayRunContent).mock.calls[0][2]?.aborted).toBe(true);
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
    expect(putPlayActiveRun).not.toHaveBeenCalled();
    expect(putWorldPlayRunProgress).not.toHaveBeenCalled();
    expect(putWorldPlayRunRebase).not.toHaveBeenCalled();
    expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.every(([value]) => value == null)).toBe(true);
  });

  it("explains Play at the exact root chooser without an inert Load or campaign creation form", async () => {
    selectedWorldHarness.legacy = true;
    vi.mocked(getPlayActiveRun).mockResolvedValue({
      schema_version: "dmb_play_active_run_v1", run_id: null, selected_at: null,
    });
    vi.mocked(listPlayRuns).mockResolvedValue({records:[]} as never);
    window.history.replaceState({}, "", "/play?choose=1");
    render(<PlaySurfacePage/>);
    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(screen.getByRole("heading",{name:"Bring your next session to life"})).toBeInTheDocument();
    expect(screen.getByText("Choose your World")).toBeInTheDocument();
    expect(screen.queryByTestId("play-load-run")).not.toBeInTheDocument();
    expect(screen.queryByTestId("play-start-run-submit")).not.toBeInTheDocument();
    expect(screen.queryByText(/No saved sessions yet/)).not.toBeInTheDocument();
  });
  it.each(["choose=1", "plan="])("offers the selected World's Plan workflow without a selection (%s)", async query => {
    window.history.replaceState({}, "", `/play?world=world-b&${query}`);
    render(<PlaySurfacePage/>);
    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(screen.getByRole("link",{name:"Open a Plan →"})).toHaveAttribute("href","/adventure?world=world-b");
    await waitFor(() => expect(screen.queryByTestId("play-existing-runs")).not.toBeInTheDocument());
    expect(listWorldPlayRuns).not.toHaveBeenCalled();
    expect(screen.queryByTestId("play-load-run")).not.toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("link", { name: "Open a Plan →" }));
    expect(getAppLocationSnapshot()).toBe("/adventure?world=world-b");
  });
  it.each([true, false])("checks guest history before offering the example Plan (existing session: %s)", async existing => {
    const guest = vi.spyOn(guestBuildSession, "guestBuildActive").mockReturnValue(true);
    try {
      const title = "Sizzek's Apprentice";
      vi.mocked(getGuestExamplePlan).mockResolvedValueOnce(existing ? null : {document_id:artifactId, revision:1});
      vi.mocked(getWorldOwnedPlanCommittedRevision).mockResolvedValue({ ...worldCommitted({ title }), kind: "plan" });
      window.history.replaceState({}, "", "/adventure?mode=run&world=world-b&choose=1");
      render(<PlaySurfacePage />);
      if (existing) {
        await waitFor(() => expect(screen.queryByTestId("play-existing-runs")).not.toBeInTheDocument());
        expect(listWorldOwnedPlans).not.toHaveBeenCalled();
        expect(getWorldOwnedPlanCommittedRevision).not.toHaveBeenCalled();
      } else {
        await waitFor(() => expect(screen.getByTestId("play-start-run-submit")).toBeEnabled());
        expect(screen.getByRole("heading", { name: title })).toBeVisible();
        expect(getWorldOwnedPlanCommittedRevision).toHaveBeenCalledExactlyOnceWith(artifactId);
      }
      expect(getGuestExamplePlan).toHaveBeenCalledExactlyOnceWith("world-b", expect.any(AbortSignal));
      expect(listWorldPlayRuns).not.toHaveBeenCalled();
    } finally {
      guest.mockRestore();
    }
  });
  it("leaves the chooser available when the guest Plan changed after selection", async () => {
    const guest = vi.spyOn(guestBuildSession, "guestBuildActive").mockReturnValue(true);
    try {
      vi.mocked(getGuestExamplePlan).mockResolvedValueOnce({document_id:artifactId, revision:1});
      vi.mocked(getWorldOwnedPlanCommittedRevision).mockResolvedValueOnce({...worldCommitted(), kind:"plan", object_revision:2});
      window.history.replaceState({}, "", "/adventure?mode=run&world=world-b&choose=1");
      render(<PlaySurfacePage />);
      await waitFor(() => expect(getWorldOwnedPlanCommittedRevision).toHaveBeenCalledWith(artifactId));
      expect(screen.queryByTestId("play-start-run-submit")).toBeNull();
      expect(screen.getByRole("link", {name:"Open a Plan →"})).toBeVisible();
    } finally {
      guest.mockRestore();
    }
  });
  it("does not offer a guest example after a failed eligibility check", async () => {
    const guest = vi.spyOn(guestBuildSession, "guestBuildActive").mockReturnValue(true);
    try {
      vi.mocked(getGuestExamplePlan).mockRejectedValueOnce(new Error("Session check unavailable"));
      window.history.replaceState({}, "", "/adventure?mode=run&world=world-b&choose=1");
      render(<PlaySurfacePage />);
      expect(await screen.findByText("Session check unavailable")).toBeVisible();
      expect(listWorldOwnedPlans).not.toHaveBeenCalled();
      expect(listWorldPlayRuns).not.toHaveBeenCalled();
    } finally {
      guest.mockRestore();
    }
  });
  it("aborts the previous World's run inventory when navigation changes", async () => {
    const first = deferred<Awaited<ReturnType<typeof listWorldPlayRuns>>>();
    let firstSignal: AbortSignal | undefined;
    vi.mocked(listWorldPlayRuns).mockImplementation((worldId, { signal } = {}) => {
      if (worldId === "world-b") {
        firstSignal = signal;
        return first.promise;
      }
      return Promise.resolve({ schema_version: "dmb_world_play_runs_list_v2", records: [] });
    });
    window.history.replaceState({}, "", `/play?world=world-b&choose=1&plan=${artifactId}`);
    const view = render(<PlaySurfacePage />);
    await waitFor(() => expect(firstSignal).toBeDefined());

    await act(async () => {
      selectedWorldHarness.worldId = "world-a";
      window.history.replaceState({}, "", "/play?world=world-a&choose=1");
      window.dispatchEvent(new PopStateEvent("popstate"));
      view.rerender(<PlaySurfacePage />);
    });

    expect(firstSignal?.aborted).toBe(true);
    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    await act(async () => {
      first.resolve({ schema_version: "dmb_world_play_runs_list_v2", records: [worldRun()] });
      await first.promise;
    });
    expect(screen.queryByTestId(`play-session-${runId}`)).not.toBeInTheDocument();
  });
  it("shows only the selected Plan's latest run with its title and notes", async () => {
    window.history.replaceState({}, "", `/play?world=world-b&choose=1&plan=${artifactId}`);
    vi.mocked(getWorldPlayActiveRun).mockResolvedValue(worldActiveRun(runId));
    const active = worldRun({ progress: { ...worldRun().progress, notes_by_element_id: { "scene:gate": "The gate is sealed", "scene:empty": " " } } });
    const newer = worldRun({ run_id: secondRunId, updated_at: "2026-10-18T18:10:00Z" });
    const other = worldRun({ run_id: "ffffffff-ffff-4fff-8fff-ffffffffffff", playable_artifact_id: newerWorkRevisionId, updated_at: "2026-10-19T00:00:00Z" });
    vi.mocked(listWorldPlayRuns).mockResolvedValue({
      schema_version: "dmb_world_play_runs_list_v2",
      records: [other, { ...active, updated_at: "2026-10-18T18:20:00Z" }, newer],
      source_titles: { [artifactId]: "Approach to Edge" },
    });
    render(<PlaySurfacePage />);
    expect(await screen.findByRole("heading", { name: "Approach to Edge" })).toBeInTheDocument();
    const resume = await screen.findByRole("link", { name: /Resume session · Approach to Edge/ });
    expect((await import("./review/sessionReviewApi")).readSessionReview).not.toHaveBeenCalled();
    expect(resume).toHaveAttribute("href", expect.stringContaining(runId));
    expect(listWorldOwnedPlans).not.toHaveBeenCalled();
    expect(listWorldOwnedRunbooks).not.toHaveBeenCalled();
    expect(resume).toHaveTextContent("1 saved note");
    expect(resume).toHaveTextContent("Last played");
    expect(resume).not.toHaveTextContent(runId);
    expect(screen.queryByText("Other sessions (1)")).not.toBeInTheDocument();
    expect(screen.queryByText("Sessions from other Plans (1)")).not.toBeInTheDocument();
    expect(screen.queryByText("Start a new session from this Plan")).not.toBeInTheDocument();
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
    expect(putWorldPlayRunProgress).not.toHaveBeenCalled();
    expect(screen.getAllByRole("link", { name: /Resume session/ })).toHaveLength(1);
  });

  it("uses the newest matching run when titles are unavailable", async () => {
    window.history.replaceState({}, "", `/play?world=world-b&choose=1&plan=${artifactId}`);
    vi.mocked(listWorldPlayRuns).mockResolvedValue({ schema_version: "dmb_world_play_runs_list_v2", records: [worldRun(), worldRun({ run_id: secondRunId, updated_at: "2026-10-18T18:10:00Z" })] });
    render(<PlaySurfacePage />);
    const resume = await screen.findByRole("link", { name: /Resume session · Saved session/ });
    expect(resume).toHaveAttribute("href", expect.stringContaining(secondRunId));
    expect(getWorldOwnedPlanSnapshot).toHaveBeenCalledExactlyOnceWith(artifactId);
    expect(resume).not.toHaveTextContent(secondRunId);
    expect(screen.queryByText("Choose a Run")).not.toBeInTheDocument();
  });

  it("uses one committed revision for the linked Adventure heading and enabled session start", async () => {
    vi.mocked(getWorldOwnedPlanCommittedRevision).mockResolvedValue({ ...worldCommitted({ revision_n: 7, work_revision_id: newerWorkRevisionId }), kind: "plan" });
    window.history.replaceState({}, "", `/adventure?mode=run&world=world-b&choose=1&plan=${artifactId}&plan_revision=7&plan_work_revision_id=${newerWorkRevisionId}&plan_sha256=${shaA}`);
    vi.mocked(listWorldPlayRuns).mockResolvedValue({ schema_version: "dmb_world_play_runs_list_v2", records: [] });
    render(<PlaySurfacePage />);
    expect(await screen.findByRole("heading", { name: "North Gate" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("play-start-run-submit")).toBeEnabled());
    expect(getWorldOwnedPlanSnapshot).not.toHaveBeenCalled();
    expect(getWorldOwnedPlanCommittedRevision).toHaveBeenCalledExactlyOnceWith(artifactId);
  });

  it("does not recommend an unrelated session when the selected Plan has never been played", async () => {
    window.history.replaceState({}, "", `/play?world=world-b&choose=1&plan=${newerWorkRevisionId}`);
    vi.mocked(getWorldPlayActiveRun).mockResolvedValue(worldActiveRun(runId));
    vi.mocked(listWorldPlayRuns).mockResolvedValue({ schema_version: "dmb_world_play_runs_list_v2", records: [worldRun()] });
    render(<PlaySurfacePage />);
    expect(await screen.findByRole("link", { name: "Open this Plan →" })).toHaveAttribute(
      "href", `/adventure?world=world-b&documentId=${newerWorkRevisionId}`,
    );
    expect(await screen.findByText("You haven’t played this Plan yet.")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Resume session/ })).not.toBeInTheDocument();
    expect(screen.getByText("Start this Adventure").parentElement).toHaveAttribute("open");
    expect(await screen.findByTestId("play-start-plan-unavailable")).toHaveTextContent("Plan revision not found");
    expect(getWorldOwnedPlanSnapshot).not.toHaveBeenCalled();
    expect(getWorldOwnedPlanCommittedRevision).toHaveBeenCalledExactlyOnceWith(newerWorkRevisionId);
  });

  it("rejects a foreign World V2 Run without using campaign V1", async () => {
    vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun({ world_id: "world-a" }));
    render(<PlaySurfacePage />);
    expect(await screen.findByText(`Run ${runId} does not belong to World world-b.`)).toBeInTheDocument();
    expect(getWorldPlayRun).toHaveBeenCalledExactlyOnceWith(runId, "world-b");
    expect(getPlayRun).not.toHaveBeenCalled();
    expect(putPlayActiveRun).not.toHaveBeenCalled();
  });

  it("lists, selects, and resumes a World V2 Run from its exact World Runbook pin", async () => {
    const committed = worldCommitted({ markdown: worldPlayableMarkdown });
    window.history.replaceState({}, "", `/play?world=world-b&choose=1&plan=${artifactId}`);
    vi.mocked(listWorldPlayRuns).mockResolvedValue({
      schema_version: "dmb_world_play_runs_list_v2",
      records: [worldRun()],
    });
    vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun());
    manifestFixture.mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: runId,
      playable_artifact_id: artifactId,
      playable_revision: 1,
      playable_content_sha256: shaA,
      beats: [{ beat_id: "beat:approach" }],
      scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }],
      choices: [], options: [], edges: [],
      sealed_at: "2026-09-30T00:00:00Z",
    });
    vi.mocked(getWorldOwnedRunbookCommittedRevision).mockResolvedValue(committed);

    const user = userEvent.setup();
    render(<PlaySurfacePage />);

    const listedRun = await screen.findByTestId(`play-session-${runId}`);
    expect(listedRun).toHaveTextContent("Resume session");
    expect(listedRun).not.toHaveTextContent(runId);
    await user.click(listedRun);

    const ready = await screen.findByTestId("play-surface-ready");
    expect(ready).toHaveAttribute("data-play-campaign-id", "");
    expect(await screen.findByRole("heading", { name: "Gate" })).toBeInTheDocument();
    expect(playDetails("play-source-cue")).toHaveTextContent("Created from saved Runbook version 1");
    expect(getWorldPlayRun).toHaveBeenCalledWith(runId, "world-b");
    expect(listWorldPlayRuns).toHaveBeenCalledExactlyOnceWith("world-b", { artifactId, chooser: true, latestOnly: true, signal: expect.any(AbortSignal) });
    expect(listPlayRuns).not.toHaveBeenCalled();
    expect(getWorldPlayRunOpening).toHaveBeenCalledExactlyOnceWith(runId, "world-b");
    expect(getWorldOwnedPlanCommittedRevision).not.toHaveBeenCalled();
    expect(getWorldOwnedRunbookCommittedRevision).toHaveBeenCalledWith(artifactId, "world-b", 1, shaA);
    expect(getWorldOwnedRunbookCommittedRevision).toHaveBeenCalledWith(artifactId, "world-b");
    expect(getPlayRun).not.toHaveBeenCalled();
    expect(putWorldPlayActiveRun).toHaveBeenCalledWith("world-b", runId);
    expect(putPlayActiveRun).not.toHaveBeenCalled();
  });

  it("discards a stale active opening when a scene edit lands during resume",async()=>{
    window.history.replaceState({}, "", "/play?world=world-b");
    mockReadyWorldRuns();
    vi.mocked(getWorldPlayActiveRun).mockResolvedValue(worldActiveRun());
    vi.mocked(getWorldPlayRun).mockImplementationOnce(async()=>{
      observeDocumentReceipt({world:"world-b",documentId:playFieldKey(runId,"scene_note"),turn:"edit",undone:false});
      return worldRun();
    });
    render(<PlaySurfacePage/>);
    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();
    expect(getWorldPlayRunOpening).toHaveBeenCalledTimes(2);
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });

  it("reenters the exact World Run through the scoped active pointer and validates its detail", async () => {
    const committed = worldCommitted({ markdown: worldPlayableMarkdown });
    window.history.replaceState({}, "", "/play?world=world-b");
    vi.mocked(getWorldPlayActiveRun).mockResolvedValue(worldActiveRun());
    vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun());
    manifestFixture.mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: runId,
      playable_artifact_id: artifactId,
      playable_revision: 1,
      playable_content_sha256: shaA,
      beats: [{ beat_id: "beat:approach" }],
      scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }],
      choices: [], options: [], edges: [],
      sealed_at: "2026-09-30T00:00:00Z",
    });
    vi.mocked(getWorldOwnedRunbookCommittedRevision).mockResolvedValue(committed);

    const resumed = render(<PlaySurfacePage />);

    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Gate" })).toBeInTheDocument();
    expect(getWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b");
    expect(getWorldPlayRunOpening).toHaveBeenCalledExactlyOnceWith(runId, "world-b");
    expect(getWorldPlayRun).toHaveBeenCalledExactlyOnceWith(runId, "world-b");
    expect(window.location.search).toBe(`?world=world-b&run=${runId}&mode=run`);
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
    expect(getPlayActiveRun).not.toHaveBeenCalled();
    expect(putPlayActiveRun).not.toHaveBeenCalled();

    resumed.unmount();
    render(<PlaySurfacePage />);
    expect(await screen.findByRole("heading", { name: "Gate" })).toBeInTheDocument();
    expect(getWorldPlayRun).toHaveBeenCalledTimes(2);
    expect(getWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b");
  });

  function openPlayRoute(href: string) {
    act(() => {
      window.history.pushState({}, "", href);
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
  }

  it("selects the same Run again after another World pointer is read", async () => {
    mockReadyWorldRuns([runId, secondRunId]);
    vi.mocked(getWorldPlayActiveRun).mockResolvedValueOnce(worldActiveRun(secondRunId));
    window.history.replaceState({}, "", `/play?world=world-b&run=${runId}`);
    render(<PlaySurfacePage />);

    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();
    await waitFor(() => expect(putWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b", runId));

    await act(async () => {
      window.history.pushState({}, "", "/play?world=world-b");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    await waitFor(() => expect(new URLSearchParams(window.location.search).get("run")).toBe(secondRunId));
    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();
    expect(putWorldPlayActiveRun).toHaveBeenCalledTimes(1);

    openPlayRoute(`/play?world=world-b&run=${runId}`);
    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();

    await waitFor(() => expect(putWorldPlayActiveRun).toHaveBeenCalledTimes(2));
    expect(putWorldPlayActiveRun).toHaveBeenLastCalledWith("world-b", runId);
  });

  it("allows an explicit same-Run selection to retry after the active-pointer PUT fails", async () => {
    mockReadyWorldRuns([runId]);
    vi.mocked(putWorldPlayActiveRun)
      .mockRejectedValueOnce(new Error("pointer write failed"))
      .mockResolvedValue(worldActiveRun());
    window.history.replaceState({}, "", `/play?world=world-b&run=${runId}`);
    const user = userEvent.setup();
    render(<PlaySurfacePage />);

    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();
    expect(await screen.findByTestId("play-active-run-save-warning")).toHaveTextContent("pointer write failed");
    expect(putWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b", runId);

    openPlayRoute(`/play?world=world-b&choose=1&plan=${artifactId}`);
    await user.click(await screen.findByTestId(`play-session-${runId}`));
    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();

    await waitFor(() => expect(putWorldPlayActiveRun).toHaveBeenCalledTimes(2));
    expect(putWorldPlayActiveRun).toHaveBeenLastCalledWith("world-b", runId);
  });

  it("does not repeat the active-pointer PUT when a same-Run progress update triggers re-admission", async () => {
    mockReadyWorldRuns([runId]);
    vi.mocked(putWorldPlayRunProgress).mockResolvedValue(worldRun({
      run_revision: 2,
      playable_revision: 2,
      playable_work_revision_id: newerWorkRevisionId,
      playable_content_sha256: shaB,
    }));
    window.history.replaceState({}, "", `/play?world=world-b&run=${runId}`);
    const user = userEvent.setup();
    render(<PlaySurfacePage />);

    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();
    await waitFor(() => expect(putWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b", runId));
    await user.click(screen.getByRole("button", { name: /Notes · Gate/ }));
    fireEvent.change(screen.getByLabelText("Scene note"), { target: { value: "Trigger exact Run re-admission." } });
    await user.click(screen.getByRole("button", { name: "Save note now", exact: true }));

    await waitFor(() => expect(getWorldPlayRun).toHaveBeenCalledTimes(2));
    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();
    expect(putWorldPlayRunProgress).toHaveBeenCalledTimes(1);
    expect(putWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b", runId);
  });

  it("drops a queued World selection after returning to the first Run", async () => {
    mockReadyWorldRuns([runId, secondRunId]);
    const first = deferred<Awaited<ReturnType<typeof putWorldPlayActiveRun>>>();
    vi.mocked(putWorldPlayActiveRun).mockReturnValueOnce(first.promise).mockResolvedValue(worldActiveRun());
    window.history.replaceState({}, "", `/play?world=world-b&run=${runId}`);
    render(<PlaySurfacePage />);
    await waitFor(() => expect(putWorldPlayActiveRun).toHaveBeenCalledOnce());
    openPlayRoute(`/play?world=world-b&run=${secondRunId}`);
    await screen.findByTestId("play-surface-ready");
    openPlayRoute(`/play?world=world-b&run=${runId}`);
    await screen.findByTestId("play-surface-ready");
    expect(getWorldPlayRunOpening).toHaveBeenCalledTimes(3);
    await act(async () => first.resolve(worldActiveRun()));
    await waitFor(() => expect(putWorldPlayActiveRun).toHaveBeenCalledTimes(2));
    expect(putWorldPlayActiveRun).not.toHaveBeenCalledWith("world-b", secondRunId);
  });

  it.each([false, true])("keeps a newer World selection fence on late failure (note saved while queued: %s)", async queued => {
    mockReadyWorldRuns([runId, secondRunId]);
    const firstSelection = deferred<Awaited<ReturnType<typeof putWorldPlayActiveRun>>>();
    vi.mocked(putWorldPlayActiveRun).mockImplementation(async (_worldId, selectedRunId) => {
      if (selectedRunId === runId) return firstSelection.promise;
      return worldActiveRun(selectedRunId);
    });
    vi.mocked(putWorldPlayRunProgress).mockResolvedValue(worldRun({
      run_id: secondRunId,
      run_revision: 2,
      playable_revision: 2,
      playable_work_revision_id: newerWorkRevisionId,
      playable_content_sha256: shaB,
    }));
    window.history.replaceState({}, "", `/play?world=world-b&run=${runId}`);
    const user = userEvent.setup();
    render(<PlaySurfacePage />);

    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();
    await waitFor(() => expect(putWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b", runId));
    openPlayRoute(`/play?world=world-b&run=${secondRunId}`);
    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();

    async function saveNote() {
      await user.click(screen.getByRole("button", { name: /Notes · Gate/ }));
      fireEvent.change(screen.getByLabelText("Scene note"), { target: { value: "Trigger exact Run re-admission." } });
      await user.click(screen.getByRole("button", { name: "Save note now", exact: true }));
      await waitFor(() => expect(getWorldPlayRun).toHaveBeenCalledTimes(3));
      await screen.findByTestId("play-surface-ready");
    }
    if (queued) await saveNote();
    await act(async () => {
      firstSelection.reject(new Error("stale pointer PUT failed"));
    });
    await waitFor(() => expect(putWorldPlayActiveRun).toHaveBeenCalledTimes(2));
    expect(putWorldPlayActiveRun).toHaveBeenLastCalledWith("world-b", secondRunId);

    if (!queued) await saveNote();
    expect(putWorldPlayActiveRun).toHaveBeenCalledTimes(2);
  });

  it("keeps the exact saved Plan source cue at version 3 after the current Plan advances to 4", async () => {
    const planRun = worldRun({ playable_revision: 3, run_revision: 2, playable_work_revision_id: workRevisionId });
    const committedPlan: WorldOwnedCommittedRevisionV2 = {
      schema_version: "dmb_workspace_committed_revision_v2",
      scope_mode: "world",
      world_id: "world-b",
      campaign_id: null,
      document_id: artifactId,
      kind: "plan",
      title: "North Gate Plan",
      status: "discarded",
      object_revision: 9,
      work_revision_id: workRevisionId,
      revision_n: 3,
      markdown: worldPlayableMarkdown,
      content_sha256: shaA,
      has_divergent_working_copy: true,
      target_relpath: null,
    };
    vi.mocked(getWorldPlayRun).mockResolvedValue(planRun);
    manifestFixture.mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: runId,
      playable_artifact_id: artifactId,
      playable_revision: 3,
      playable_content_sha256: shaA,
      beats: [{ beat_id: "beat:approach" }],
      scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }],
      choices: [], options: [], edges: [],
      sealed_at: "2026-09-30T00:00:00Z",
    });
    mockOpening("plan");
    const currentPlan = {
      ...committedPlan,
      status: "active" as const,
      object_revision: 10,
      work_revision_id: newerWorkRevisionId,
      revision_n: 4,
      content_sha256: shaB,
    };
    vi.mocked(getWorldOwnedPlanCommittedRevision).mockImplementation(async (_documentId, revisionN) => (
      revisionN === undefined ? currentPlan : committedPlan
    ));

    render(<PlaySurfacePage />);

    expect(await screen.findByTestId("play-surface-ready")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Gate" })).toBeInTheDocument();
    expect(playDetails("play-source-cue")).toHaveTextContent("Created from saved Plan version 3");
    expect(screen.queryByText(/version 4/)).not.toBeInTheDocument();
    expect(getWorldOwnedPlanCommittedRevision).toHaveBeenCalledExactlyOnceWith(artifactId, 3);
    expect(getWorldOwnedRunbookCommittedRevision).not.toHaveBeenCalled();
    expect(putWorldPlayRunRebase).not.toHaveBeenCalled();
    expect(putWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b", runId);
    expect(putPlayActiveRun).not.toHaveBeenCalled();
  });

  it("keeps a chooser when World active detail belongs to another World", async () => {
    window.history.replaceState({}, "", "/play?world=world-b");
    vi.mocked(getWorldPlayActiveRun).mockResolvedValue(worldActiveRun());
    vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun({ world_id: "world-a" }));
    render(<PlaySurfacePage />);
    await waitFor(() => expect(screen.getByTestId("play-run-chooser")).toBeInTheDocument());
    expect(window.location.search).toBe("?world=world-b");
    expect(getWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b");
    expect(getWorldPlayRun).toHaveBeenCalledWith(runId, "world-b");
    expect(getPlayRun).not.toHaveBeenCalled();
    expect(getPlayActiveRun).not.toHaveBeenCalled();
    expect(putPlayActiveRun).not.toHaveBeenCalled();
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });

  it("uses the empty World v2 pointer as an explicit chooser state", async () => {
    window.history.replaceState({}, "", "/play?world=world-b");
    vi.mocked(getWorldPlayActiveRun).mockResolvedValue(worldActiveRun(null));
    render(<PlaySurfacePage />);

    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(window.location.search).toBe("?world=world-b");
    expect(getWorldPlayRun).not.toHaveBeenCalled();
    expect(getPlayActiveRun).not.toHaveBeenCalled();
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });

  it("does not navigate through an invalid World active pointer", async () => {
    window.history.replaceState({}, "", "/play?world=world-b");
    vi.mocked(getWorldPlayActiveRun).mockResolvedValue({
      ...worldActiveRun(),
      run_id: "not-a-canonical-run-id",
    });
    render(<PlaySurfacePage />);

    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(await screen.findByTestId("play-active-run-warning")).toHaveTextContent("malformed");
    expect(window.location.search).toBe("?world=world-b");
    expect(getWorldPlayRun).not.toHaveBeenCalled();
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });

  it("keeps the World chooser when the active pointer cannot be resolved in World V2", async () => {
    window.history.replaceState({}, "", "/play?world=world-b");
    vi.mocked(getWorldPlayActiveRun).mockResolvedValue(worldActiveRun());
    vi.mocked(getWorldPlayRun).mockRejectedValue(new Error("World detail unavailable"));
    render(<PlaySurfacePage />);

    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(await screen.findByTestId("play-active-run-warning")).toHaveTextContent("Choose a Run explicitly");
    expect(window.location.search).toBe("?world=world-b");
    expect(getWorldPlayActiveRun).toHaveBeenCalledExactlyOnceWith("world-b");
    expect(getWorldPlayRun).toHaveBeenCalledWith(runId, "world-b");
    expect(getPlayRun).not.toHaveBeenCalled();
    expect(putPlayActiveRun).not.toHaveBeenCalled();
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });

  it("ignores a late World V2 detail after navigation returns to the chooser", async () => {
    let resolveWorldRun: ((run: WorldPlayRunRecordV2) => void) | null = null;
    vi.mocked(getWorldPlayRun).mockImplementation(() => new Promise((resolve) => {
      resolveWorldRun = resolve;
    }));
    vi.mocked(getWorldPlayActiveRun).mockResolvedValue(worldActiveRun());
    render(<PlaySurfacePage />);
    expect(await screen.findByTestId("play-status-loading")).toBeInTheDocument();

    await act(async () => {
      window.history.pushState({}, "", "/play?world=world-b&choose=1");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    await act(async () => {
      resolveWorldRun?.(worldRun());
    });

    await waitFor(() => expect(getWorldPlayRun).toHaveBeenCalledWith(runId, "world-b"));
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
    expect(getWorldPlayRunContent).not.toHaveBeenCalled();
    expect(getWorldOwnedRunbookCommittedRevision).not.toHaveBeenCalled();
    expect(getPlayRun).not.toHaveBeenCalled();
  });

  it("offers an explicit same-World rebase and keeps the exact Run on conflict", async () => {
    const exact = worldCommitted();
    const current = worldCommitted({
      object_revision: 2,
      work_revision_id: newerWorkRevisionId,
      revision_n: 2,
      content_sha256: shaB,
      markdown: "# New Gate\n",
    });
    vi.mocked(getWorldPlayRun).mockResolvedValue(worldRun());
    manifestFixture.mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: runId,
      playable_artifact_id: artifactId,
      playable_revision: 1,
      playable_content_sha256: shaA,
      beats: [{ beat_id: "beat:approach" }], scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }], choices: [], options: [], edges: [],
      sealed_at: "2026-09-30T00:00:00Z",
    });
    vi.mocked(getWorldOwnedRunbookCommittedRevision)
      .mockResolvedValueOnce(exact)
      .mockResolvedValueOnce(current)
      .mockResolvedValueOnce(current);
    vi.mocked(putWorldPlayRunRebase).mockRejectedValue(new Error("revision changed"));
    vi.mocked(getWorldPlayRun).mockResolvedValueOnce(worldRun()).mockResolvedValueOnce(worldRun());

    const user = userEvent.setup();
    render(<PlaySurfacePage />);
    const rebase = await screen.findByTestId("play-world-run-rebase");
    expect(screen.getByText(/pinned to revision 1/)).toBeInTheDocument();
    await user.click(rebase);

    expect(putWorldPlayRunRebase).toHaveBeenCalledWith(runId, "world-b", {
      expected_run_revision: 1,
      target_playable_revision: 2,
      target_playable_content_sha256: shaB,
    });
    await waitFor(() => expect(screen.getByText(/revision changed/)).toBeInTheDocument());
    expect(getPlayRun).not.toHaveBeenCalled();
    expect(getCommittedWorkspaceRevision).not.toHaveBeenCalled();
    expect(getWorldPlayRun).toHaveBeenCalledTimes(2);
  });

  it("does not adopt a completed World B rebase after the route switches to World A", async () => {
    const exact = worldCommitted();
    const current = worldCommitted({
      object_revision: 2,
      work_revision_id: newerWorkRevisionId,
      revision_n: 2,
      content_sha256: shaB,
      markdown: "# New Gate\n",
    });
    const pendingRebase = deferred<WorldPlayRunRecordV2>();
    vi.mocked(getWorldPlayRun).mockResolvedValueOnce(worldRun());
    manifestFixture.mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: runId,
      playable_artifact_id: artifactId,
      playable_revision: 1,
      playable_content_sha256: shaA,
      beats: [{ beat_id: "beat:approach" }], scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }], choices: [], options: [], edges: [],
      sealed_at: "2026-09-30T00:00:00Z",
    });
    vi.mocked(getWorldOwnedRunbookCommittedRevision)
      .mockResolvedValueOnce(exact)
      .mockResolvedValueOnce(current)
      .mockResolvedValueOnce(current);
    vi.mocked(putWorldPlayRunRebase).mockReturnValueOnce(pendingRebase.promise);

    const user = userEvent.setup();
    const view = render(<PlaySurfacePage />);
    await user.click(await screen.findByTestId("play-world-run-rebase"));
    await waitFor(() => expect(putWorldPlayRunRebase).toHaveBeenCalledWith(runId, "world-b", {
      expected_run_revision: 1,
      target_playable_revision: 2,
      target_playable_content_sha256: shaB,
    }));

    await act(async () => {
      selectedWorldHarness.worldId = "world-a";
      window.history.replaceState({}, "", "/play?world=world-a&choose=1");
      window.dispatchEvent(new PopStateEvent("popstate"));
      view.rerender(<PlaySurfacePage />);
    });
    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open a Plan →" })).toHaveAttribute("href", "/adventure?world=world-a");
    expect(listWorldPlayRuns).not.toHaveBeenCalled();

    await act(async () => {
      pendingRebase.resolve(worldRun({
        playable_revision: 2,
        playable_work_revision_id: newerWorkRevisionId,
        playable_content_sha256: shaB,
        run_revision: 2,
        rebased_from_run_revision: 1,
      }));
      await pendingRebase.promise;
    });

    expect(screen.getByTestId("play-run-chooser")).toBeInTheDocument();
    expect(window.location.search).toBe("?world=world-a&choose=1");
    expect(getWorldPlayRun).toHaveBeenCalledExactlyOnceWith(runId, "world-b");
    expect(getPlayRun).not.toHaveBeenCalled();
    expect(listPlayRuns).not.toHaveBeenCalled();
  });

  it("does not adopt World B after an uncertain rebase is confirmed by exact reconciliation", async () => {
    const exact = worldCommitted();
    const current = worldCommitted({
      object_revision: 2,
      work_revision_id: newerWorkRevisionId,
      revision_n: 2,
      content_sha256: shaB,
      markdown: "# New Gate\n",
    });
    const pendingRebase = deferred<WorldPlayRunRecordV2>();
    const pendingReconciliation = deferred<WorldPlayRunRecordV2>();
    vi.mocked(getWorldPlayRun)
      .mockResolvedValueOnce(worldRun())
      .mockReturnValueOnce(pendingReconciliation.promise);
    manifestFixture.mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: runId,
      playable_artifact_id: artifactId,
      playable_revision: 1,
      playable_content_sha256: shaA,
      beats: [{ beat_id: "beat:approach" }], scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }], choices: [], options: [], edges: [],
      sealed_at: "2026-09-30T00:00:00Z",
    });
    vi.mocked(getWorldOwnedRunbookCommittedRevision)
      .mockResolvedValueOnce(exact)
      .mockResolvedValueOnce(current)
      .mockResolvedValueOnce(current);
    vi.mocked(putWorldPlayRunRebase).mockReturnValueOnce(pendingRebase.promise);

    const user = userEvent.setup();
    const view = render(<PlaySurfacePage />);
    await user.click(await screen.findByTestId("play-world-run-rebase"));
    await waitFor(() => expect(putWorldPlayRunRebase).toHaveBeenCalledWith(runId, "world-b", {
      expected_run_revision: 1,
      target_playable_revision: 2,
      target_playable_content_sha256: shaB,
    }));

    await act(async () => {
      selectedWorldHarness.worldId = "world-a";
      window.history.replaceState({}, "", "/play?world=world-a&choose=1");
      window.dispatchEvent(new PopStateEvent("popstate"));
      view.rerender(<PlaySurfacePage />);
    });
    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open a Plan →" })).toHaveAttribute("href", "/adventure?world=world-a");
    expect(listWorldPlayRuns).not.toHaveBeenCalled();

    await act(async () => {
      pendingRebase.reject(new Error("rebase response lost"));
    });
    await waitFor(() => expect(getWorldPlayRun).toHaveBeenCalledTimes(2));
    await act(async () => {
      pendingReconciliation.resolve(worldRun({
        playable_revision: 2,
        playable_work_revision_id: newerWorkRevisionId,
        playable_content_sha256: shaB,
        run_revision: 2,
        rebased_from_run_revision: 1,
      }));
      await pendingReconciliation.promise;
    });

    expect(screen.getByTestId("play-run-chooser")).toBeInTheDocument();
    expect(window.location.search).toBe("?world=world-a&choose=1");
    expect(getWorldPlayRun).toHaveBeenCalledTimes(2);
    expect(getPlayRun).not.toHaveBeenCalled();
    expect(listPlayRuns).not.toHaveBeenCalled();
  });
});

vi.mock("../graphLens/NativeGraphInspection", () => ({
  NativeGraphInspection: ({ onChoose }: { onChoose: (pin: unknown, id: string, label: string) => void }) =>
    <button onClick={() => onChoose({ managed_world_id: "world-b", scope_mode: "world", campaign_id: null }, "loc:edge", "Edge")}>Choose Edge</button>,
}));

function effectiveFixture(world = "world-b", id = runId) {
  const markdown = "<!-- dmb-playable-element:v2 kind=beat id=beat:one -->\n## One\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n### Gate\n\nOrigin prose.\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:hall -->\n### Hall\n\nHall prose.\n";
  const hash = (text: string) => createHash("sha256").update(text).digest("hex");
  const run = worldRun({ run_id: id, world_id: world, playable_content_sha256: hash(markdown),
    progress: { ...worldRun().progress, current_beat_id: "beat:one", current_scene_id: "scene:gate", notes_by_element_id: { "scene:gate": "Retained note" } } });
  const committed = { ...worldCommitted({ markdown, content_sha256: hash(markdown) }), world_id: world, kind: "plan" as const };
  const manifest = { schema_version: "dmb_play_run_reference_manifest_v2" as const, run_id: id, playable_artifact_id: artifactId,
    playable_revision: 1, playable_content_sha256: hash(markdown), sealed_at: "2026-10-18T00:00:00Z", beats: [{ beat_id: "beat:one" }],
    scenes: [{ scene_id: "scene:gate", beat_id: "beat:one" }, { scene_id: "scene:hall", beat_id: "beat:one" }], choices: [], options: [], edges: [] };
  const text = markdown.replace("Origin prose.", 'Session prose.\n\n| Item | Value |\n| --- | --- |\n| Gate | Open |\n\n> [!GM-NOTE]\n> Keep watch.\n\n![Map](dmb-media:dddddddd-dddd-4ddd-8ddd-dddddddddddd "dmb-image:v1 width=50 collapsed=false")');
  const content: PlayRunContent = { schema_version: "dmb_world_play_run_content_v1", world_id: world, run_id: id,
    origin: { playable_artifact_id: artifactId, playable_revision: 1, playable_work_revision_id: workRevisionId, playable_content_sha256: hash(markdown) },
    source: "edition", edition_revision: 2, edition_revision_id: newerWorkRevisionId, markdown: text, content_sha256: hash(text),
    structure_sha256: shaA, committed_at: "2026-10-18T01:00:00Z", observed_run_revision: 1 };
  return { run, committed, manifest, content, hash };
}
function mockEffectiveFixture() {
  mockOpening("plan");
  vi.mocked(getWorldPlayRun).mockImplementation(async (id, world) => effectiveFixture(world, id).run);
  manifestFixture.mockImplementation(async (id, world) => effectiveFixture(world, id).manifest);
  vi.mocked(getWorldOwnedPlanCommittedRevision).mockImplementation(async () => effectiveFixture(selectedWorldHarness.worldId).committed);
  vi.mocked(getWorldPlayRunContent).mockImplementation(async (id, world) => effectiveFixture(world, id).content);
}
describe("World session-copy projection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal("crypto", webcrypto);
    window.localStorage.clear();
    selectedWorldHarness.worldId = "world-b";
    selectedWorldHarness.legacy = false;
    window.history.replaceState({}, "", `/play?world=world-b&run=${runId}`);
    mockEffectiveFixture();
  });
  it("reuses scene prose and Contents during the first unsaved scene note update", async () => {
    const references = await import("../worldContext/worldContextReferences");
    const prose = vi.spyOn(references, "sceneProse");
    try {
      render(<PlaySurfacePage />);
      await userEvent.click(await screen.findByRole("button", { name: /Notes · Gate/ }));
      const hallReads = () => prose.mock.calls.filter(([scene]) => "id" in scene && scene.id === "scene:hall").length;
      expect(hallReads()).toBeGreaterThan(0);
      prose.mockClear();
      fireEvent.change(screen.getByLabelText("Scene note"), { target: { value: "Gate" } });
      expect(screen.getByTestId("play-session-copy-agent-notice")).toBeInTheDocument();
      expect(prose).not.toHaveBeenCalled();
    } finally { prose.mockRestore(); }
  });

  it("changes the card hint without reopening the Run or changing progress", async () => {
    render(<PlaySurfacePage />);
    await screen.findByText("Session prose.");
    const hint = (suffix: string) => act(() => {
      window.history.pushState({}, "", `/play?world=world-b&run=${runId}${suffix}`);
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    hint("&card=scene%3Ahall");
    expect(await screen.findByTestId("play-workspace-inspect")).toHaveTextContent("Hall prose.");
    hint("");
    expect(await screen.findByTestId("play-workspace-current")).toHaveTextContent("Session prose.");
    expect(getWorldPlayRunOpening).toHaveBeenCalledOnce();
    expect(putWorldPlayRunProgress).not.toHaveBeenCalled();
  });

  it("opens cited session evidence without admitting the live Run", async () => {
    const read = vi.spyOn(evidenceApi, "readSessionEvidence").mockRejectedValue(new Error("Unavailable evidence"));
    try {
      window.history.replaceState({}, "", `/play?world=world-b&run=${runId}&evidence_revision=4`);
      render(<PlaySurfacePage />);
      expect(await screen.findByRole("alert")).toHaveTextContent("Unavailable evidence");
      expect(read).toHaveBeenCalledExactlyOnceWith("world-b", runId, 4);
      expect(getWorldPlayRunOpening).not.toHaveBeenCalled();
      expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
    } finally { read.mockRestore(); }
  });

  it("keeps a missing Plan pin on the Plan path without probing a Runbook", async () => {
    vi.mocked(getWorldOwnedPlanCommittedRevision).mockRejectedValueOnce(new LiveApiError("Missing Plan pin", 404));
    render(<PlaySurfacePage />);
    await screen.findByText(/Missing Plan pin/);
    expect(getWorldOwnedRunbookCommittedRevision).not.toHaveBeenCalled();
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });

  it("starts the pinned revision and effective content reads together after one opening read", async () => {
    const data = effectiveFixture();
    const revision = deferred<typeof data.committed>();
    vi.mocked(getWorldOwnedPlanCommittedRevision).mockReturnValueOnce(revision.promise);

    render(<PlaySurfacePage />);
    await waitFor(() => expect(getWorldOwnedPlanCommittedRevision).toHaveBeenCalledWith(artifactId, 1));
    expect(getWorldPlayRunOpening).toHaveBeenCalledExactlyOnceWith(runId, "world-b");
    expect(getWorldPlayRunContent).toHaveBeenCalledExactlyOnceWith(runId, "world-b", expect.any(AbortSignal));
    expect(screen.queryByText("Session prose.")).not.toBeInTheDocument();

    await act(async () => { revision.resolve(data.committed); });
    expect(await screen.findByText("Session prose.")).toBeInTheDocument();
  });
  it("aborts pending effective content on navigation while the pinned revision is pending", async () => {
    const data = effectiveFixture();
    const revision = deferred<typeof data.committed>();
    const content = deferred<PlayRunContent>();
    vi.mocked(getWorldOwnedPlanCommittedRevision).mockReturnValueOnce(revision.promise);
    vi.mocked(getWorldPlayRunContent).mockReturnValueOnce(content.promise);

    render(<PlaySurfacePage />);
    await waitFor(() => expect(getWorldPlayRunContent).toHaveBeenCalledOnce());
    const signal = vi.mocked(getWorldPlayRunContent).mock.calls[0][2];
    expect(signal?.aborted).toBe(false);

    act(() => {
      window.history.pushState({}, "", "/play?world=world-b&choose=1");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(signal?.aborted).toBe(true);

    await act(async () => {
      revision.resolve(data.committed);
      content.resolve(data.content);
    });
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });
  it("reports opt-in Run timing and bytes only after the saved card appears", async () => {
    window.history.replaceState({}, "", `/play?world=world-b&run=${runId}&runTiming=1`);
    const now = performance.now() + 500;
    const resource = {
      initiatorType: "fetch", startTime: now, responseStart: now + 20, responseEnd: now + 25,
      transferSize: 195, encodedBodySize: 95, decodedBodySize: 400,
    };
    const resources = vi.spyOn(performance, "getEntriesByType").mockReturnValue([
      { ...resource, name: `${location.origin}/api/live/world-play-runs/v2/${runId}/opening?world_id=world-b` },
      { ...resource, name: `${location.origin}/api/live/workspace-documents/${artifactId}/committed-revision/1` },
      { ...resource, name: `${location.origin}/api/live/world-play-runs/v2/${runId}/content?world_id=world-b` },
      { ...resource, name: `${location.origin}/api/live/world-play-runs/v2/another-run/content` },
    ] as PerformanceResourceTiming[]);
    const report = vi.spyOn(console, "info").mockImplementation(() => undefined);
    try {
      render(<PlaySurfacePage />);
      expect(report).not.toHaveBeenCalled();
      expect(await screen.findByText("Session prose.")).toBeInTheDocument();
      await waitFor(() => expect(report).toHaveBeenCalledWith("Run startup timing", expect.any(String)));
      const [, json] = report.mock.calls.find(([event]) => event === "Run startup timing")!;
      const timing = JSON.parse(json as string);
      const points = timing.points.map(([point]: [string, number]) => point);
      expect(points[0]).toBe("run record validated");
      expect(points.slice(1, 4)).toEqual(expect.arrayContaining([
        "manifest and revision validated", "pinned deck checked", "effective content validated",
      ]));
      expect(points.slice(4)).toEqual(["effective deck checked", "admission ready", "first card frame opportunity"]);
      expect(timing.requests).toEqual([
        expect.objectContaining({ kind: "run and manifest", transferBytes: 195 }),
        expect.objectContaining({ kind: "pinned Plan revision", transferBytes: 195, decodedBodyBytes: 400 }),
        expect.objectContaining({ kind: "effective content", encodedBodyBytes: 95 }),
      ]);
      expect(json).not.toContain(runId);
      expect(json).not.toContain("world-b");
    } finally {
      resources.mockRestore();
      report.mockRestore();
    }
  });
  it.each([new TypeError("Failed to fetch"), new LiveApiError("Run recovery pending", 503)])(
    "retries the exact Run after %s without changing the active pointer",
    async error => {
      vi.mocked(getWorldPlayRun).mockRejectedValueOnce(error);
      const exactHref = window.location.href;
      const user = userEvent.setup();
      render(<PlaySurfacePage />);

      const retry = await screen.findByRole("button", { name: "Retry exact Run" });
      expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
      retry.focus();
      await user.keyboard("{Enter}");

      expect(await screen.findByText("Session prose.")).toBeInTheDocument();
      expect(window.location.href).toBe(exactHref);
      expect(vi.mocked(getWorldPlayRun).mock.calls).toEqual([[runId, "world-b"], [runId, "world-b"]]);
      expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
    },
  );
  it("retries the exact Run when the effective-content fetch fails", async () => {
    vi.mocked(getWorldPlayRunContent).mockRejectedValueOnce(new TypeError("Failed to fetch"));
    render(<PlaySurfacePage />);
    await userEvent.click(await screen.findByRole("button", { name: "Retry exact Run" }));

    expect(await screen.findByText("Session prose.")).toBeInTheDocument();
    expect(getWorldPlayRunContent).toHaveBeenCalledTimes(2);
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });
  it("blocks an invalid opening before loading content or selecting the Run", async () => {
    vi.mocked(getWorldPlayRunOpening).mockRejectedValueOnce(new TypeError("World Play Run manifest does not match the requested Run."));
    render(<PlaySurfacePage />);
    expect(await screen.findByText(/manifest does not match the requested Run/)).toBeInTheDocument();
    expect(getWorldPlayRunContent).not.toHaveBeenCalled();
    expect(getWorldOwnedPlanCommittedRevision).not.toHaveBeenCalled();
    expect(putWorldPlayActiveRun).not.toHaveBeenCalled();
  });
  it.each(["Plan", "Scene"] as const)("saves %s context in the active Run and shows it after reopening", async scope => {
    const data = effectiveFixture();
    const planWrite = vi.spyOn(await import("../api/liveApi"), "prepareTiptapMarkdownWrite");
    let saved = data.content;
    const canonical = (value: unknown): string => Array.isArray(value) ? `[${value.map(canonical).join(",")}]`
      : typeof value === "object" && value !== null ? `{${Object.keys(value).sort().map(key => `${JSON.stringify(key)}:${canonical((value as Record<string, unknown>)[key])}`).join(",")}}`
        : JSON.stringify(value) ?? "null";
    vi.mocked(getWorldPlayRunContent).mockImplementation(async () => saved);
    vi.mocked(putWorldPlayRunContentCommand).mockImplementation(async (run, world, commandId, request) => {
      expect(run).toBe(runId);
      expect(world).toBe(data.content.world_id);
      const row = "Location: [Edge](#dmb-ref:graph-node:loc:edge)\n\n";
      expect(request.markdown).toBe(scope === "Plan"
        ? row + data.content.markdown
        : data.content.markdown.replace("Hall prose.", row + "Hall prose."));
      saved = { ...saved, edition_revision: 3, edition_revision_id: "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        markdown: request.markdown, content_sha256: data.hash(request.markdown) };
      return {
        schema_version: "dmb_world_play_run_content_receipt_v1", world_id: world, run_id: run,
        command_id: commandId, request_sha256: data.hash(canonical({ world_id: world, run_id: run, command_id: commandId, ...request })),
        origin: saved.origin, expected_edition_revision: request.expected_edition_revision,
        expected_content_sha256: request.expected_content_sha256, accepted_edition_revision: saved.edition_revision,
        accepted_edition_revision_id: saved.edition_revision_id!, accepted_content_sha256: saved.content_sha256,
        committed_at: saved.committed_at, observed_run_revision: saved.observed_run_revision,
      };
    });
    const user = userEvent.setup();
    const view = render(<PlaySurfacePage />);
    const inspectHall = () => user.click(screen.getByRole("button", { name: "Show scene: Hall", exact: true }));
    await screen.findByTestId("play-workspace-current");
    if (scope === "Scene") {
      const currentPanel = await screen.findByRole("complementary", { name: "Scene context" });
      await user.click(within(currentPanel).getByRole("button", { name: "Add World reference" }));
      expect(within(currentPanel).getByRole("button", { name: "Choose Edge" })).toBeVisible();
      await inspectHall();
    }
    const panel = await screen.findByRole("complementary", { name: `${scope} context` });
    expect(within(panel).queryByRole("button", { name: "Choose Edge" })).not.toBeInTheDocument();
    await user.click(within(panel).getByRole("button", { name: "Add World reference" }));
    await user.click(within(panel).getByRole("button", { name: "Choose Edge" }));
    expect(await within(panel).findByRole("button", { name: "Open Edge in the World viewer" })).toBeVisible();
    view.unmount();
    render(<PlaySurfacePage />);
    await screen.findByTestId("play-workspace-current");
    if (scope === "Scene") {
      expect(screen.queryByRole("button", { name: "Open Edge in the World viewer" })).not.toBeInTheDocument();
      await inspectHall();
    }
    expect(await screen.findByRole("button", { name: "Open Edge in the World viewer" })).toBeVisible();
    expect(putWorldPlayRunContentCommand).toHaveBeenCalledOnce();
    expect(putWorldPlayRunProgress).not.toHaveBeenCalled();
    expect(planWrite).not.toHaveBeenCalled();
    planWrite.mockRestore();
  });

  it("switches between Adventure Toolbox tools without changing the current scene or run", async () => {
    const user = userEvent.setup();
    render(<PlaySurfacePage />);
    await screen.findByTestId("play-workspace-current");
    const toolbar = within(screen.getByTestId("surface-context-host"));
    for (const name of ["Scene encounter", "Rules Lawyer", "Statblocks", "Prepared tables", "Image Library", "Loose ends"]) {
      expect(toolbar.queryByRole("button", { name, exact: true })).not.toBeInTheDocument();
    }
    await user.click(toolbar.getByRole("button", { name: "Toolbox", exact: true }));
    const tools = within(await screen.findByRole("navigation", { name: "Toolbox tools" }));
    expect(tools.getByRole("button", { name: "Loose ends" })).toBeVisible();
    await user.click(tools.getByRole("button", { name: "Scene encounter" }));
    expect(tools.getByRole("button", { name: "Scene encounter" })).toHaveAttribute("aria-pressed", "true");
    await user.click(tools.getByRole("button", { name: "Statblocks" }));
    expect(tools.getByRole("button", { name: "Statblocks" })).toHaveAttribute("aria-pressed", "true");
    expect(await screen.findByRole("heading", { name: "Statblock Workbench" })).toBeInTheDocument();
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-current-scene-id", "scene:gate");
    await user.click(tools.getByRole("button", { name: "Prepared tables" }));
    expect(tools.getByRole("button", { name: "Prepared tables" })).toHaveAttribute("aria-pressed", "true");
    await user.click(toolbar.getByRole("button", { name: "Toolbox", exact: true }));
    await user.click(screen.getByRole("button", { name: "Show scene: Hall", exact: true }));
    await user.click(toolbar.getByRole("button", { name: "Toolbox", exact: true }));
    await user.click(within(await screen.findByRole("navigation", { name: "Toolbox tools" })).getByRole("button", { name: "Image Library" }));
    expect(await screen.findByLabelText("Image Studio · session copy")).toBeInTheDocument();
    expect(await screen.findByRole("textbox", { name: "Scene text" })).toHaveTextContent("Hall prose.");
    expect(toolbar.getByRole("button", { name: "Toolbox", exact: true })).toHaveAttribute("aria-expanded", "false");
    await user.click(screen.getByRole("button", { name: "Show scene: Gate", exact: true }));
    expect(screen.queryByLabelText("Image Studio · session copy")).not.toBeInTheDocument();
    await user.click(toolbar.getByRole("button", { name: "Toolbox", exact: true }));
    expect(within(await screen.findByRole("navigation", { name: "Toolbox tools" })).getByRole("button", { name: "Rules Lawyer" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-current-scene-id", "scene:gate");
    expect(putWorldPlayRunProgress).not.toHaveBeenCalled();
    expect(putWorldPlayRunContentCommand).not.toHaveBeenCalled();
  });

  it("keeps the authoring workbench out of the guest Run toolbox", async () => {
    const guest = vi.spyOn(guestBuildSession, "guestBuildActive").mockReturnValue(true);
    try {
      render(<PlaySurfacePage />);
      await screen.findByTestId("play-workspace-current");
      fireEvent.click(within(screen.getByTestId("surface-context-host")).getByRole("button", { name: "Toolbox", exact: true }));
      const tools = within(await screen.findByRole("navigation", { name: "Toolbox tools" }));
      expect(tools.queryByRole("button", { name: "Statblocks" })).not.toBeInTheDocument();
      expect(tools.queryByRole("button", { name: "Loose ends" })).not.toBeInTheDocument();
      expect(tools.getByRole("button", { name: "Rules Lawyer" })).toBeInTheDocument();
    } finally {
      guest.mockRestore();
    }
  });

  it("returns to the same World chooser in place after confirmed Trash", async () => {
    const change = vi.spyOn(trashApi, "changeWorkspaceTrash").mockImplementation(async (_, target) => ({
      ...target, status: "trashed", updated_at: "2026-11-28T00:00:00Z",
    }));
    const { showModal, close } = HTMLDialogElement.prototype;
    HTMLDialogElement.prototype.showModal = function () { this.open = true; };
    HTMLDialogElement.prototype.close = function () { this.open = false; };
    try {
      render(<PlaySurfacePage />);
      await screen.findByTestId("play-surface-ready");
      fireEvent.click(screen.getByRole("button", { name: "Delete" }));
      const dialog = screen.getByRole("dialog");
      expect(dialog).toHaveTextContent("Started 2026-09-30 00:00:00 UTC");
      fireEvent.click(within(dialog).getByRole("button", { name: "Move to Trash" }));
      await screen.findByTestId("play-run-chooser");
      expect(change).toHaveBeenCalledExactlyOnceWith("world-b", expect.objectContaining({id: runId}), "trash");
      expect(getAppLocationSnapshot()).toBe("/adventure?world=world-b&choose=1&mode=run");
      expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
      expect(listWorldPlayRuns).not.toHaveBeenCalled();
    } finally {
      change.mockRestore();
      Object.assign(HTMLDialogElement.prototype, { showModal, close });
    }
  });

  it("keeps a trashed session deep link out of the active workspace and offers recovery", async () => {
    const data=effectiveFixture();vi.mocked(getWorldPlayRun).mockResolvedValue({...data.run,lifecycle_status:"trashed"});
    const key = JSON.stringify(["dmb:stopped-run", data.run.world_id, data.run.playable_artifact_id]);
    sessionStorage.setItem(key, data.run.run_id);
    render(<WorkspacePrimaryNavigation route="play"><PlaySurfacePage /></WorkspacePrimaryNavigation>);
    expect(await screen.findByTestId("play-status-trashed")).toHaveTextContent("Session in Trash");
    expect(sessionStorage.getItem(key)).toBeNull();
    expect(screen.queryByRole("button",{name:"Trash",exact:true})).not.toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Edit session"})).not.toBeInTheDocument();
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
    expect(getWorldPlayRunContent).not.toHaveBeenCalled();
  });
  it("renders effective native text, tables, callouts and media with explicit provenance and exact saved-edition Agent registration", async () => {
    const data = effectiveFixture();
    render(<PlaySurfacePage />);
    await screen.findByTestId("play-surface-ready");
    expect(playDetails("play-source-cue")).toHaveTextContent("Session copy · revision 2");
    expect(screen.getByText("Session prose.")).toBeInTheDocument();
    expect(screen.queryByRole("status", { name: "Session copy Agent availability" })).not.toBeInTheDocument();
    expect(screen.queryByText("Origin prose.")).not.toBeInTheDocument();
    expect(screen.getByRole("table")).toHaveTextContent("Gate");
    expect(screen.getByText("Keep watch.")).toBeInTheDocument();
    expect(document.querySelector('[data-effective-content-sha256]')).toHaveAttribute("data-effective-content-sha256", data.content.content_sha256);
    expect(document.querySelector('[data-source-state="run-edition"]')).toHaveAttribute("data-work-revision-id", workRevisionId);
    expect(screen.getByTestId("scene-card-source-cue")).toHaveTextContent("Session copy · revision 2 · From Plan version 1");
    expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.at(-1)).toEqual([expect.objectContaining({ worldId: data.content.world_id, runId, runRevision: data.run.run_revision,
      contentBasis: { edition_revision: 2, edition_revision_id: data.content.edition_revision_id, content_sha256: data.content.content_sha256 } }), null]);
    expect(data.committed.markdown).toContain("Origin prose.");
  });
  it("keeps focus and draft when a late ended review arrives while typing notes", async () => {
    const { readSessionReview } = await import("./review/sessionReviewApi");
    const late = deferred<Awaited<ReturnType<typeof readSessionReview>>>();
    vi.mocked(readSessionReview).mockReturnValueOnce(late.promise);
    const {run, content} = effectiveFixture();
    render(<PlaySurfacePage />);
    const notes = await screen.findByRole("button", { name: /Notes · Gate/ });
    await userEvent.click(notes);
    const input = screen.getByLabelText("Scene note");
    fireEvent.change(input, { target: { value: "Still typing" } });
    const scope = { world_id: run.world_id, run_id: run.run_id };
    await act(async () => late.resolve({ ...scope, source_changed: false, review: {
      ...scope, schema_version: "dmb_session_review_v1", revision: 1, status: "ended",
      updated_at: run.created_at, final_thoughts: "Saved", checkpoint: {
        run_revision: run.run_revision, captured_at: run.created_at, progress: { notes_by_element_id: {} }, content,
      },
    } }));
    expect(await screen.findByRole("button", { name: "Reopen play" })).toBeInTheDocument();
    expect(notes).toHaveAttribute("aria-expanded", "true");
    expect(input).toHaveFocus();
    expect(input).toHaveValue("Still typing");
  });
  it("clears floating scene notes on review entry without losing a pending note", async () => {
    const data = effectiveFixture();
    const pending = deferred<WorldPlayRunRecordV2>();
    vi.mocked(putWorldPlayRunProgress).mockReturnValue(pending.promise);
    render(<PlaySurfacePage />);
    const notes = await screen.findByRole("button", { name: /Notes · Gate/ });
    await userEvent.click(notes);
    fireEvent.change(screen.getByLabelText("Scene note"), { target: { value: "Keep this note" } });
    await userEvent.click(screen.getByRole("button", { name: "End session" }));
    expect(notes).toHaveAttribute("aria-expanded", "false");
    const finish = await screen.findByRole("button", { name: "Finish session" });
    expect(finish).toBeDisabled();
    await userEvent.click(notes);
    expect(screen.getByLabelText("Scene note")).toHaveValue("Keep this note");
    await waitFor(() => expect(putWorldPlayRunProgress).toHaveBeenCalled());
    await act(async () => pending.resolve({ ...data.run, run_revision: data.run.run_revision + 1,
      progress: { ...data.run.progress, notes_by_element_id: { "scene:gate": "Keep this note" } } }));
    await waitFor(() => expect(finish).toBeEnabled());
    expect(notes).toHaveAttribute("aria-expanded", "true");
  });
  it("blocks Buddy for unsaved and saving scene notes, then publishes the accepted Run revision", async () => {
    const data = effectiveFixture();
    const pending = deferred<WorldPlayRunRecordV2>();
    vi.mocked(putWorldPlayRunProgress).mockReturnValue(pending.promise);
    render(<PlaySurfacePage />);
    await screen.findByTestId("play-surface-ready");
    expect(vi.mocked(useCombatProjection).mock.calls.at(-1)?.[2]).toMatchObject({tourRun:runPins(data.run)});
    await userEvent.click(screen.getByRole("button", { name: /Notes · Gate/ }));
    fireEvent.change(screen.getByLabelText("Scene note"), { target: { value: "A new saved scene note." } });
    await waitFor(() => expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.at(-1)?.[0]).toBeNull());
    await waitFor(() => expect(putWorldPlayRunProgress).toHaveBeenCalled());
    expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.at(-1)?.[0]).toBeNull();
    expect(screen.getByRole("button", {name:"Delete",exact:true})).toBeDisabled();
    await act(async () => pending.resolve({ ...data.run, run_revision: data.run.run_revision + 1,
      progress: { ...data.run.progress, notes_by_element_id: { "scene:gate": "A new saved scene note." } } }));
    await waitFor(() => expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.at(-1)).toEqual([
      expect.objectContaining({ runRevision: data.run.run_revision + 1, contentBasis: expect.objectContaining({ edition_revision: 2 }) }), null,
    ]));
    expect(vi.mocked(useCombatProjection).mock.calls.at(-1)?.[2]).toMatchObject({tourRun:runPins({...data.run,run_revision:data.run.run_revision+1})});
  });
  it("keeps Buddy blocked while a recovered scene note draft hydrates", async () => {
    const first = render(<PlaySurfacePage />);
    await screen.findByTestId("play-surface-ready");
    await userEvent.click(screen.getByRole("button", { name: /Notes · Gate/ }));
    fireEvent.change(screen.getByLabelText("Scene note"), { target: { value: "Recovered unsaved note." } });
    first.unmount();
    vi.mocked(usePublishWorldPlayConversation).mockClear();
    render(<PlaySurfacePage />);
    await screen.findByTestId("play-surface-ready");
    await userEvent.click(screen.getByRole("button", { name: /Notes · Gate/ }));
    expect(screen.getByLabelText("Scene note")).toHaveValue("Recovered unsaved note.");
    expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.every(([context]) => context === null)).toBe(true);
  });
  it("retains the session copy after a progress/notes refresh and does not fetch a newer legacy source to demand rebase", async () => {
    const data = effectiveFixture();
    mockOpening("runbook");
    vi.mocked(getWorldOwnedRunbookCommittedRevision).mockResolvedValue({ ...data.committed, kind: "runbook" });
    vi.mocked(putWorldPlayRunProgress).mockImplementation(async (_id, _world, request) => ({ ...data.run, run_revision: 2, progress: request.progress }));
    const user = userEvent.setup();
    render(<PlaySurfacePage />);
    await screen.findByText("Session prose.");
    await user.click(screen.getByRole("button", { name: "Show scene: Hall", exact: true }));
    await user.click(screen.getByTestId("play-make-current"));
    await waitFor(() => expect(putWorldPlayRunProgress).toHaveBeenCalledOnce());
    expect(playDetails("play-source-cue")).toHaveTextContent("Session copy · revision 2");
    await user.click(screen.getByRole("button", { name: "Show scene: Gate", exact: true }));
    expect(await screen.findByText("Session prose.")).toBeInTheDocument();
    expect(getWorldOwnedRunbookCommittedRevision).toHaveBeenCalledTimes(1);
    expect(putWorldPlayRunRebase).not.toHaveBeenCalled();
    expect(vi.mocked(putWorldPlayRunProgress).mock.calls[0][2].progress.notes_by_element_id).toEqual(data.run.progress.notes_by_element_id);
  });
  it.each(["world", "origin", "hash", "missing"])("fails closed for %s content without rendering the original as fallback", async kind => {
    const data = effectiveFixture();
    if (kind === "missing") vi.mocked(getWorldPlayRunContent).mockRejectedValue(new LiveApiError("missing edition", 404));
    else vi.mocked(getWorldPlayRunContent).mockResolvedValue({ ...data.content,
      ...(kind === "world" ? { world_id: "foreign" } : kind === "origin" ? { origin: { ...data.content.origin, playable_revision: 99 } } : { markdown: "tampered" }) });
    render(<PlaySurfacePage />);
    await screen.findByTestId("play-status-integrity_failure");
    expect(screen.queryByText("Origin prose.")).not.toBeInTheDocument();
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
  });
  it("keeps an unmodified revision zero session on the original projection and Agent path", async () => {
    const data = effectiveFixture();
    vi.mocked(getWorldPlayRunContent).mockResolvedValue({ ...data.content, source: "pinned", edition_revision: 0, edition_revision_id: null,
      markdown: data.committed.markdown, content_sha256: data.run.playable_content_sha256 });
    render(<PlaySurfacePage />);
    expect(await screen.findByTestId("play-workspace-current")).toHaveTextContent("Origin prose.");
    expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.at(-1)?.[0]).toMatchObject({ runId, runRevision: 1 });
    expect(screen.queryByText(/Session copy · revision/)).not.toBeInTheDocument();
    expect(screen.queryByTestId("play-session-copy-agent-notice")).not.toBeInTheDocument();
  });
  it("shows the Agent limitation and gates sends as soon as an unsaved first session-copy draft exists", async () => {
    const data = effectiveFixture();
    vi.mocked(getWorldPlayRunContent).mockResolvedValue({ ...data.content, source: "pinned", edition_revision: 0, edition_revision_id: null,
      markdown: data.committed.markdown, content_sha256: data.run.playable_content_sha256 });
    const user = userEvent.setup();
    render(<PlaySurfacePage />);
    expect(await screen.findByTestId("play-workspace-current")).toHaveTextContent("Origin prose.");
    await user.click(screen.getByTestId("play-current-moment-cockpit").querySelector(".play-inline-scene-reader p")!);
    await screen.findByRole("textbox", { name: "Scene text" });
    const surface = screen.getByTestId("play-session-copy-visual");
    const tiptap = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
    act(() => { tiptap.commands.insertContentAt(tiptap.state.doc.content.size - 1, " First unsaved edit."); });
    expect(await screen.findByRole("status", { name: "Session copy Agent availability" }))
      .toHaveTextContent("Save your session changes before asking Buddy.");
    expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.at(-1))
      .toEqual([null, expect.stringContaining("Save your session changes")]);
    expect(putWorldPlayRunProgress).not.toHaveBeenCalled();
    expect(screen.getByRole("button", {name:"Delete",exact:true})).toBeDisabled();
    expect(screen.queryByRole("button", {name:"Trash",exact:true})).not.toBeInTheDocument();
  });
  it("keeps the current scene and its note when an edited session copy is accepted", async () => {
    const data = effectiveFixture();
    const edited = data.content.markdown.replace("Hall prose.\n", "Hall prose. Revised on the card.\n\n");
    const canonical = (value: unknown): string => Array.isArray(value) ? `[${value.map(canonical).join(",")}]`
      : typeof value === "object" && value !== null ? `{${Object.keys(value).sort().map(key => `${JSON.stringify(key)}:${canonical((value as Record<string, unknown>)[key])}`).join(",")}}`
        : JSON.stringify(value) ?? "null";
    vi.mocked(getWorldPlayRun).mockResolvedValue({ ...data.run, progress: { ...data.run.progress,
      notes_by_element_id: { ...data.run.progress.notes_by_element_id, "scene:hall": "Keep this scene note." } } });
    vi.mocked(putWorldPlayRunProgress).mockImplementation(async (_id, _world, request) => ({ ...data.run, run_revision: 2, progress: request.progress }));
    vi.mocked(putWorldPlayRunContentCommand).mockImplementation(async (_run, _world, commandId, request) => ({
      schema_version: "dmb_world_play_run_content_receipt_v1", world_id: data.content.world_id, run_id: data.content.run_id,
      command_id: commandId, request_sha256: data.hash(canonical({ world_id: data.content.world_id, run_id: data.content.run_id, command_id: commandId, ...request })),
      origin: data.content.origin, expected_edition_revision: request.expected_edition_revision,
      expected_content_sha256: request.expected_content_sha256, accepted_edition_revision: request.expected_edition_revision + 1,
      accepted_edition_revision_id: "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee", accepted_content_sha256: data.hash(request.markdown),
      committed_at: "2026-10-18T02:00:00Z", observed_run_revision: 2,
    }));
    vi.mocked(getWorldPlayRunContent).mockImplementation(async () => putWorldPlayRunContentCommand.mock.calls.length
      ? { ...data.content, source: "edition", edition_revision: 3, edition_revision_id: "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        markdown: edited, content_sha256: data.hash(edited), committed_at: "2026-10-18T02:00:00Z" }
      : data.content);

    const user = userEvent.setup();
    render(<PlaySurfacePage />);
    await screen.findByText("Session prose.");
    await user.click(screen.getByRole("button", { name: "Show scene: Hall", exact: true }));
    await user.click(screen.getByTestId("play-make-current"));
    await waitFor(() => expect(putWorldPlayRunProgress).toHaveBeenCalledOnce());
    await user.click(screen.getByTestId("play-current-moment-cockpit").querySelector(".play-inline-scene-reader p")!);
    const editor = await screen.findByRole("textbox", { name: "Scene text" });
    const surface = screen.getByTestId("play-session-copy-visual");
    const tiptap = (surface.querySelector(".ProseMirror") as HTMLElement & { editor: import("@tiptap/core").Editor }).editor;
    act(() => { tiptap.commands.insertContentAt(tiptap.state.doc.content.size - 1, " Revised on the card."); });
    await waitFor(() => expect(putWorldPlayRunContentCommand).toHaveBeenCalledOnce(), { timeout: 5000 });
    expect(editor).toHaveTextContent("Hall prose. Revised on the card.");
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-current-scene-id", "scene:hall");
    await waitFor(() => expect(vi.mocked(usePublishWorldPlayConversation).mock.calls.at(-1)?.[0]).toMatchObject({ runId, runRevision: 2,
      contentBasis: { edition_revision: 3, edition_revision_id: "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee", content_sha256: data.hash(edited) } }));
    expect(screen.queryByTestId("play-session-copy-agent-notice")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Notes · Hall/ })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Notes · Hall/ }));
    expect(screen.getByLabelText("Scene note")).toHaveValue("Keep this scene note.");
    expect(putWorldPlayRunProgress).toHaveBeenCalledTimes(1);
  });
  it("fences late World A→B→A content and failures even when the Run ID repeats", async () => {
    const old = deferred<PlayRunContent>();
    vi.mocked(getWorldPlayRunContent).mockReturnValueOnce(old.promise);
    const view = render(<PlaySurfacePage />);
    await waitFor(() => expect(getWorldPlayRunContent).toHaveBeenCalledOnce());
    await act(async () => { selectedWorldHarness.worldId = "world-c"; window.history.pushState({}, "", `/play?world=world-c&run=${runId}`); window.dispatchEvent(new PopStateEvent("popstate")); view.rerender(<PlaySurfacePage />); });
    await screen.findByText("Session prose.");
    await act(async () => { selectedWorldHarness.worldId = "world-b"; window.history.pushState({}, "", `/play?world=world-b&run=${runId}`); window.dispatchEvent(new PopStateEvent("popstate")); view.rerender(<PlaySurfacePage />); });
    await waitFor(() => expect(getWorldPlayRunContent).toHaveBeenCalledTimes(3));
    await screen.findByText("Session prose.");
    await act(async () => old.reject(new LiveApiError("Stale A failure", 404)));
    expect(screen.getByText("Session prose.")).toBeInTheDocument();
    expect(screen.queryByText("Stale A failure")).not.toBeInTheDocument();
  });
});
