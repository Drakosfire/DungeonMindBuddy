import {recapRun as heldRecapRun,quoteReceipt as recapQuoteReceipt,decisionReceipt as semanticReceipt,sourceHash as recapSourceHash} from './buildRecapCorrection.testSupport';
import type { ReactNode } from "react";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { Editor } from "@tiptap/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as liveApi from "../api/liveApi";
import * as worldApi from "../api/buildWorldbuildingApi";
vi.mock("../api/buildWorldbuildingApi", async (original) => ({
  ...await original<typeof import("../api/buildWorldbuildingApi")>(),
  launchBuildWorldbuilding:vi.fn(), recoverBuildWorldbuilding:vi.fn(),
  readAutomaticMarkdownStatus:vi.fn(),
}));
import { useMarkdownCanvasSession } from "../markdownCanvas/MarkdownCanvasSession";
import { DOCUMENT_SAVE_COMMAND_ID } from "../markdownCanvas/markdownCanvasTypes";
import {
  buildInitialWorkspaceDocumentLocalState,
  writeWorkspaceDocumentLocalState,
  workspaceDocumentStorageKey,
} from "../tiptap/state/tiptapLocalState";
import { BuildCanvasTestProvider } from "./buildCanvasTestProvider";
import { useBuildExtraction, validateExactRunIdentity, validateHandoffHref } from "./useBuildExtraction";

vi.mock("../api/liveApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/liveApi")>();
  return {
    ...actual,
    getWorkspaceDocumentSnapshot: vi.fn(),
    launchExtractionRun: vi.fn(),
    getExtractionRunStatus: vi.fn(),
    prepareTiptapMarkdownWrite: vi.fn(),
    commitTiptapMarkdownWrite: vi.fn(),
  };
});

const DOC_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const DOC_B = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
const RUN_A = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee";
const RUN_B = "ffffffff-ffff-4fff-8fff-ffffffffffff";
const ARTIFACT_A = "artifact:worldbuilding:a";
const ARTIFACT_B = "artifact:worldbuilding:b";

function snapshotFor(documentId: string, revision: number, sha: string, contentStatus: "draft" | "committed" = "committed") {
  return {
    schema_version: "dmb_workspace_document_snapshot_v1" as const,
    record: {
      schema_version: "dmb_workspace_document_record_v1" as const,
      document_id: documentId,
      title: "Source",
      campaign_id: "eldyrwild",
      target_session: null,
      kind: "worldbuilding_source" as const,
      target_relpath: `out/workspace/worldbuilding/${documentId}.md`,
      status: "active" as const,
      content_status: contentStatus,
      revision,
      created_at: "2026-07-22T00:00:00Z",
      updated_at: "2026-07-22T00:00:00Z",
      source_domain: "worldbuilding",
      document_class: "lore",
      authority_state: "draft" as const,
      visibility_state: "internal" as const,
    },
    markdown: "# Source\n",
    content_sha256: sha,
    file_fingerprint: "fp",
    file_exists: true,
    loaded_revision: revision,
  };
}

function writeCleanLocal(documentId: string, revision: number, sha: string, dirty = false) {
  const state = {
    ...buildInitialWorkspaceDocumentLocalState({
      documentId,
      title: "Source",
      campaignId: "eldyrwild",
      kind: "worldbuilding_source",
      targetSession: null,
      surface: "build",
      baseRevision: revision,
      baseContentSha256: sha,
      starterContent: { type: "doc", content: [] },
    }),
    dirty,
  };
  writeWorkspaceDocumentLocalState(window.localStorage, state);
}

function statusEnvelope(args: {
  runId: string;
  artifactId: string;
  documentId: string;
  revision: number;
  sha: string;
  profileId?: string;
  status?: "prepared" | "reviewable" | "failed";
}) {
  return {
    schema_version: "dmb_extraction_run_status_v1" as const,
    run: {
      schema_version: "dmb_extraction_run_v1" as const,
      version: "1.0",
      run_id: args.runId,
      source_artifact_id: args.artifactId,
      source_domain: "worldbuilding",
      profile_id: args.profileId ?? "worldbuilding_shepherds_flock_v0@0.1",
      status: args.status ?? "reviewable",
    },
    source_artifact_id: args.artifactId,
    document_id: args.documentId,
    document_revision: args.revision,
    source_content_sha256: args.sha,
    graph_review_handoff: {
      href: `/build?extractionRunId=${args.runId}&sourceArtifactId=${args.artifactId}&documentId=${args.documentId}&revision=${args.revision}`,
      extraction_run_id: args.runId,
      source_artifact_id: args.artifactId,
      document_id: args.documentId,
      document_revision: args.revision,
    },
  };
}

function launchEnvelope(args: {
  runId: string;
  artifactId: string;
  documentId: string;
  revision: number;
  sha: string;
  profileId?: string;
  status?: "prepared" | "reviewable" | "failed";
  failure_kind?: string | null;
  diagnostics?: string[];
}) {
  const status = statusEnvelope({ ...args, status: args.status ?? "prepared" });
  return {
    schema_version: "dmb_extraction_run_launch_v1" as const,
    run: status.run,
    source_artifact_id: status.source_artifact_id,
    document_id: status.document_id,
    document_revision: status.document_revision,
    source_content_sha256: status.source_content_sha256,
    failure_kind: args.failure_kind ?? null,
    diagnostics: args.diagnostics ?? [],
    graph_review_handoff: status.graph_review_handoff,
  };
}

describe("validateExactRunIdentity", () => {
  it("rejects a foreign document identity", () => {
    const response = statusEnvelope({
      runId: RUN_A,
      artifactId: ARTIFACT_A,
      documentId: DOC_A,
      revision: 2,
      sha: "sha-a",
    });
    const result = validateExactRunIdentity({
      selectedDocumentId: DOC_B,
      requestedRunId: RUN_A,
      response,
    });
    expect(result.ok).toBe(false);
  });

  it("rejects a launch response with the wrong revision", () => {
    const response = statusEnvelope({
      runId: RUN_A,
      artifactId: ARTIFACT_A,
      documentId: DOC_A,
      revision: 3,
      sha: "sha-a",
    });
    const result = validateExactRunIdentity({
      selectedDocumentId: DOC_A,
      requestedRunId: RUN_A,
      response,
      expectedDocumentRevision: 2,
      expectedContentSha256: "sha-a",
    });
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.reason).toMatch(/revision/i);
  });

  it("rejects a launch response with the wrong source digest", () => {
    const response = statusEnvelope({
      runId: RUN_A,
      artifactId: ARTIFACT_A,
      documentId: DOC_A,
      revision: 2,
      sha: "sha-bbb",
    });
    const result = validateExactRunIdentity({
      selectedDocumentId: DOC_A,
      requestedRunId: RUN_A,
      response,
      expectedDocumentRevision: 2,
      expectedContentSha256: "sha-a",
    });
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.reason).toMatch(/digest/i);
  });

  it("rejects when handoff href contains the wrong run ID", () => {
    const response = statusEnvelope({
      runId: RUN_A,
      artifactId: ARTIFACT_A,
      documentId: DOC_A,
      revision: 2,
      sha: "sha-a",
    });
    response.graph_review_handoff.href =
      `/build?extractionRunId=${RUN_B}&sourceArtifactId=${ARTIFACT_A}&documentId=${DOC_A}&revision=2`;
    const result = validateExactRunIdentity({
      selectedDocumentId: DOC_A,
      requestedRunId: RUN_A,
      response,
    });
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.reason).toMatch(/href query identities/i);
  });

  it("rejects when handoff href contains the wrong artifact, document, or revision", () => {
    const base = statusEnvelope({
      runId: RUN_A,
      artifactId: ARTIFACT_A,
      documentId: DOC_A,
      revision: 2,
      sha: "sha-a",
    });
    for (const href of [
      `/build?extractionRunId=${RUN_A}&sourceArtifactId=${ARTIFACT_B}&documentId=${DOC_A}&revision=2`,
      `/build?extractionRunId=${RUN_A}&sourceArtifactId=${ARTIFACT_A}&documentId=${DOC_B}&revision=2`,
      `/build?extractionRunId=${RUN_A}&sourceArtifactId=${ARTIFACT_A}&documentId=${DOC_A}&revision=9`,
    ]) {
      const response = {
        ...base,
        graph_review_handoff: { ...base.graph_review_handoff, href },
      };
      const result = validateExactRunIdentity({
        selectedDocumentId: DOC_A,
        requestedRunId: RUN_A,
        response,
      });
      expect(result.ok).toBe(false);
    }
  });

  it("accepts a fully matching launch response bound to the requested snapshot", () => {
    const response = statusEnvelope({
      runId: RUN_A,
      artifactId: ARTIFACT_A,
      documentId: DOC_A,
      revision: 2,
      sha: "sha-a",
    });
    const result = validateExactRunIdentity({
      selectedDocumentId: DOC_A,
      requestedRunId: RUN_A,
      response,
      expectedDocumentRevision: 2,
      expectedContentSha256: "sha-a",
    });
    expect(result.ok).toBe(true);
  });
});

describe("validateHandoffHref", () => {
  it("rejects mismatched href while leaving payload fields alone", () => {
    const handoff = statusEnvelope({
      runId: RUN_A,
      artifactId: ARTIFACT_A,
      documentId: DOC_A,
      revision: 2,
      sha: "sha-a",
    }).graph_review_handoff;
    handoff.href =
      `/build?extractionRunId=${RUN_A}&sourceArtifactId=${ARTIFACT_A}&documentId=${DOC_A}&revision=99`;
    const result = validateHandoffHref(handoff);
    expect(result.ok).toBe(false);
  });
});


function extractionWrapper(documentId: string) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <BuildCanvasTestProvider documentId={documentId}>{children}</BuildCanvasTestProvider>;
  };
}

describe("useBuildExtraction", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(worldApi.readAutomaticMarkdownStatus).mockResolvedValue({state:"none"});
    localStorage.clear();
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);
    writeCleanLocal(DOC_A, 2, "sha-a");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      snapshotFor(DOC_A, 2, "sha-a"),
    );
  });

  it("suppresses the duplicate routine launch and preserves an explicit gazetteer run", async () => {
    const sha = "a".repeat(64);
    writeCleanLocal(DOC_A, 2, sha);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshotFor(DOC_A, 2, sha));
    vi.mocked(worldApi.readAutomaticMarkdownStatus).mockResolvedValue({
      state:"pending", document_revision:2,
    });
    vi.mocked(worldApi.launchBuildWorldbuilding).mockRejectedValue(new Error("Fixture stopped after launch"));
    const {result} = renderHook(
      () => useBuildExtraction({documentId:DOC_A, worldId:"managed-a"}),
      {wrapper:extractionWrapper(DOC_A)},
    );

    await waitFor(() => expect(result.current.statusLabel).toBe("Automatic extraction in progress…"));
    await act(async () => result.current.launch());
    expect(worldApi.launchBuildWorldbuilding).not.toHaveBeenCalled();
    await act(async () => result.current.launch("gazetteer"));
    expect(worldApi.launchBuildWorldbuilding).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
      expected_revision:2,
      expected_content_sha256:sha,
      profile_id:expect.stringMatching(/gazetteer/),
    }));
    expect(result.current.pendingWorldbuilding).toBe(true);
  });

  it("keeps routine Extract unavailable while eligibility and an exact completed run are loading", async () => {
    const sha = "a".repeat(64);
    writeCleanLocal(DOC_A, 2, sha);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshotFor(DOC_A, 2, sha));
    let reportStatus!: (status: Awaited<ReturnType<typeof worldApi.readAutomaticMarkdownStatus>>) => void;
    vi.mocked(worldApi.readAutomaticMarkdownStatus).mockImplementation(() => new Promise(resolve => { reportStatus = resolve; }));
    vi.mocked(liveApi.getExtractionRunStatus).mockImplementation(() => new Promise(() => {}));
    const {result} = renderHook(
      () => useBuildExtraction({documentId:DOC_A, worldId:"managed-a"}),
      {wrapper:extractionWrapper(DOC_A)},
    );

    await waitFor(() => expect(reportStatus).toBeDefined());
    expect(result.current.routineLaunchAllowed).toBe(false);
    await act(async () => result.current.launch());
    expect(worldApi.launchBuildWorldbuilding).not.toHaveBeenCalled();

    await act(async () => reportStatus({
      state:"complete", run_id:RUN_A, document_revision:2, run_document_revision:2, source_content_sha256:sha,
    }));
    expect(result.current.routineLaunchAllowed).toBe(false);
    expect(result.current.run).toBeNull();
    await act(async () => result.current.launch());
    expect(worldApi.launchBuildWorldbuilding).not.toHaveBeenCalled();
  });

  it("does not report completion when the exact automatic read failed", async () => {
    const sha = "a".repeat(64);
    writeCleanLocal(DOC_A, 2, sha);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshotFor(DOC_A, 2, sha));
    vi.mocked(worldApi.readAutomaticMarkdownStatus).mockResolvedValue({
      state:"complete", run_id:RUN_A, document_revision:2, run_document_revision:2, source_content_sha256:sha,
    });
    vi.mocked(liveApi.getExtractionRunStatus).mockRejectedValue(new liveApi.LiveApiError("<html>secret",502));
    const {result} = renderHook(
      () => useBuildExtraction({documentId:DOC_A, worldId:"managed-a"}),
      {wrapper:extractionWrapper(DOC_A)},
    );
    await waitFor(() => expect(result.current.error).toContain("HTTP 502"));
    expect(result.current.error).not.toContain("secret");
    expect(result.current.statusLabel).toContain("Checking again");
    expect(result.current.automaticComplete).toBe(false);
    expect(worldApi.launchBuildWorldbuilding).not.toHaveBeenCalled();
  });

  it("keeps an automatic run informational after reopening its exact review URL", async () => {
    const sha = "a".repeat(64);
    writeCleanLocal(DOC_A, 2, sha);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshotFor(DOC_A, 2, sha));
    const status = statusEnvelope({runId:RUN_A, artifactId:ARTIFACT_A, documentId:DOC_A, revision:2, sha});
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue({
      ...status, run: {...status.run, review_authority:"automatic"},
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    const {result} = renderHook(
      () => useBuildExtraction({documentId:DOC_A, worldId:"managed-a"}),
      {wrapper:extractionWrapper(DOC_A)},
    );
    await waitFor(() => expect(result.current.run?.run_id).toBe(RUN_A));
    expect(result.current.handoff).not.toBeNull();
    expect(result.current.canOpenGraphReview).toBe(false);
    await act(async () => result.current.refresh());
    expect(result.current.run?.run_id).toBe(RUN_A);
    expect(result.current.canOpenGraphReview).toBe(false);
  });

  it("surfaces the exact automatic result without manually launching and clears it on a document switch", async () => {
    const sha = "a".repeat(64);
    writeCleanLocal(DOC_A, 2, sha);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshotFor(DOC_A, 2, sha));
    vi.mocked(worldApi.readAutomaticMarkdownStatus).mockResolvedValue({
      state:"complete", run_id:RUN_A, document_revision:2, run_document_revision:1, source_content_sha256:sha,
    });
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(
      statusEnvelope({runId:RUN_A, artifactId:ARTIFACT_A, documentId:DOC_A, revision:1, sha}),
    );
    const {result, rerender} = renderHook(
      ({documentId}) => useBuildExtraction({documentId, worldId:"managed-a"}),
      {initialProps:{documentId:DOC_A}, wrapper:extractionWrapper(DOC_A)},
    );
    await waitFor(() => expect(result.current.statusLabel).toBe("Automatic extraction complete"));
    expect(result.current.automaticComplete).toBe(true);
    expect(result.current.run?.run_id).toBe(RUN_A);
    expect(result.current.canOpenGraphReview).toBe(false);
    expect(worldApi.launchBuildWorldbuilding).not.toHaveBeenCalled();
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBeNull();
    window.history.pushState({}, "", `/build?documentId=${DOC_B}`);
    rerender({documentId:DOC_B});
    expect(result.current.automaticComplete).toBe(false);
    expect(result.current.run).toBeNull();
    expect(result.current.canOpenGraphReview).toBe(false);
  });

  it("retains a timed-out managed World request and recovers the exact run after remount", async () => {
    const sha="a".repeat(64);
    writeCleanLocal(DOC_A,2,sha);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshotFor(DOC_A,2,sha));
    vi.mocked(worldApi.launchBuildWorldbuilding).mockRejectedValue(new Error("Connection lost"));
    const first=renderHook(()=>useBuildExtraction({documentId:DOC_A,worldId:"managed-a"}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(first.result.current.canLaunch).toBe(true));
    await act(async()=>{await first.result.current.launch();});
    expect(first.result.current.pendingWorldbuilding).toBe(true);
    const request=vi.mocked(worldApi.launchBuildWorldbuilding).mock.calls[0][0];
    expect(localStorage.getItem(worldApi.worldbuildingRecoveryKey("managed-a",DOC_A))).toContain(request.request_id);
    first.unmount();
    const envelope=statusEnvelope({runId:RUN_A,artifactId:ARTIFACT_A,documentId:DOC_A,revision:2,sha});
    vi.mocked(worldApi.recoverBuildWorldbuilding).mockResolvedValue({...envelope,run:{...envelope.run,
      lineage:{build_launch:{schema:"dmb_build_worldbuilding_launch_v1",request}}}});
    const second=renderHook(()=>useBuildExtraction({documentId:DOC_A,worldId:"managed-a"}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(second.result.current.pendingWorldbuilding).toBe(true));
    await act(async()=>{await second.result.current.recoverWorldbuilding();});
    expect(worldApi.recoverBuildWorldbuilding).toHaveBeenCalledWith(request);
    expect(second.result.current.run?.run_id).toBe(RUN_A);
    expect(second.result.current.pendingWorldbuilding).toBe(false);
    expect(worldApi.launchBuildWorldbuilding).toHaveBeenCalledTimes(1);
  });

  it("retains an exact run id from the URL across refresh", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(
      statusEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
        status: "prepared",
      }),
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => {
      expect(result.current.run?.run_id).toBe(RUN_A);
    });
    expect(liveApi.getExtractionRunStatus).toHaveBeenCalledWith(RUN_A);

    await act(async () => {
      await result.current.refresh();
    });
    expect(liveApi.getExtractionRunStatus).toHaveBeenLastCalledWith(RUN_A);
    expect(result.current.run?.run_id).toBe(RUN_A);
  });

  it("blocks launch when local editor is dirty", async () => {
    writeCleanLocal(DOC_A, 2, "sha-a", true);
    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.snapshot).not.toBeNull());
    expect(result.current.canLaunch).toBe(false);
    await act(async () => {
      await result.current.launch();
    });
    expect(liveApi.launchExtractionRun).not.toHaveBeenCalled();
    expect(result.current.error).toMatch(/local changes/i);
  });

  it("blocks launch when dirty local base diverges from snapshot (conflict)", async () => {
    // Clean base mismatches are healed by authoring open into snapshot authority.
    // A dirty divergent base is a conflict and must not admit extraction.
    writeCleanLocal(DOC_A, 1, "sha-a", true);
    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.snapshot).not.toBeNull());
    expect(result.current.canLaunch).toBe(false);
    await act(async () => {
      await result.current.launch();
    });
    expect(liveApi.launchExtractionRun).not.toHaveBeenCalled();
    expect(result.current.error).toMatch(/conflict|ready|local|revision|admission/i);
  });

  it("does not admit extraction from a manufactured envelope outside the canvas session", async () => {
    // Plugin cannot bypass canvas admission by calling launch while dirty.
    writeCleanLocal(DOC_A, 2, "sha-stale", true);
    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.snapshot).not.toBeNull());
    expect(result.current.canLaunch).toBe(false);
    await act(async () => {
      await result.current.launch();
    });
    expect(liveApi.launchExtractionRun).not.toHaveBeenCalled();
    expect(result.current.error).toBeTruthy();
  });

  it("launches with both revision and digest when local state matches snapshot", async () => {
    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue(
      launchEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }),
    );
    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canLaunch).toBe(true));
    await act(async () => {
      await result.current.launch();
    });
    expect(liveApi.launchExtractionRun).toHaveBeenCalledWith({
      document_id: DOC_A,
      expected_revision: 2,
      expected_content_sha256: "sha-a",
      profile_id: "worldbuilding_shepherds_flock_v0",
      profile_version: "0.1",
    });
    expect(result.current.run?.run_id).toBe(RUN_A);
    expect(window.location.search).toContain(`extractionRunId=${RUN_A}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_A);
  });

  it("submits gazetteer selection with exact saved revision and digest", async () => {
    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue(
      launchEnvelope({
        runId: RUN_A,
        profileId: "worldbuilding_gazetteer_v1@1.10",
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }),
    );
    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A, profile: "gazetteer" }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canLaunch).toBe(true));
    await act(async () => {
      await result.current.launch();
    });
    expect(liveApi.launchExtractionRun).toHaveBeenCalledWith({
      document_id: DOC_A,
      expected_revision: 2,
      expected_content_sha256: "sha-a",
      profile_id: "worldbuilding_gazetteer_v1",
      profile_version: "1.10",
    });
    expect(result.current.run?.run_id).toBe(RUN_A);
    expect(window.location.search).toContain(`extractionRunId=${RUN_A}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_A);
  });

  it("keeps a pending launch pinned to its submitted profile", async () => {
    const response = launchEnvelope({
        runId: RUN_A,
        profileId: "worldbuilding_gazetteer_v1@1.10",
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      });
    let resolveLaunch!: (value: typeof response) => void;
    vi.mocked(liveApi.launchExtractionRun).mockImplementation(() => new Promise((resolve) => { resolveLaunch = resolve; }));
    let selectedProfile: "pilot" | "gazetteer" = "gazetteer";
    const { result, rerender } = renderHook(() => useBuildExtraction({ documentId: DOC_A, profile: selectedProfile }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canLaunch).toBe(true));
    act(() => { void result.current.launch(); });
    await waitFor(() => expect(liveApi.launchExtractionRun).toHaveBeenCalledTimes(1));
    selectedProfile = "pilot";
    rerender();
    await act(async () => { resolveLaunch(response); });
    expect(liveApi.launchExtractionRun).toHaveBeenCalledWith({
      document_id: DOC_A,
      expected_revision: 2,
      expected_content_sha256: "sha-a",
      profile_id: "worldbuilding_gazetteer_v1",
      profile_version: "1.10",
    });
    expect(result.current.run?.run_id).toBe(RUN_A);
    expect(window.location.search).toContain(`extractionRunId=${RUN_A}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_A);
  });

  it.each(["worldbuilding_shepherds_flock_v0@0.1", "worldbuilding_gazetteer_v1@1.5", "worldbuilding_gazetteer_v1@2.0", undefined])("rejects wrong or missing returned profile %s", async (returnedProfile) => {
    const response = launchEnvelope({
        runId: RUN_A,
        profileId: "worldbuilding_gazetteer_v1@1.10",
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      });
    if (returnedProfile === undefined) delete (response.run as { profile_id?: string }).profile_id;
    else response.run.profile_id = returnedProfile;
    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue(response);
    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A, profile: "gazetteer" }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canLaunch).toBe(true));
    await act(async () => {
      await result.current.launch();
    });
    expect(result.current.error).toContain("different or missing profile");
    expect(result.current.handoff).toBeNull();
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBeNull();
  });

  it("clears handoff when URL run belongs to another document", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_B}&extractionRunId=${RUN_A}`);
    writeCleanLocal(DOC_B, 3, "sha-b");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      snapshotFor(DOC_B, 3, "sha-b"),
    );
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(
      statusEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }),
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_B }), { wrapper: extractionWrapper(DOC_B) });
    await waitFor(() => {
      expect(result.current.run?.run_id).toBe(RUN_A);
    });
    expect(result.current.handoff).toBeNull();
    expect(result.current.canOpenGraphReview).toBe(false);
    expect(result.current.error).toMatch(/different workspace document/i);
  });

  it("keeps server-derived revision N after document advances to N+1", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    writeCleanLocal(DOC_A, 3, "sha-a3");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      snapshotFor(DOC_A, 3, "sha-a3"),
    );
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(
      statusEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }),
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => {
      expect(result.current.handoff?.document_revision).toBe(2);
    });
    expect(result.current.handoff?.document_revision).not.toBe(3);
    expect(result.current.canOpenGraphReview).toBe(true);
  });

  it("does not adopt mismatched launch identity into URL or storage", async () => {
    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue({
      ...launchEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }),
      document_id: DOC_B,
      graph_review_handoff: {
        href: `/build?extractionRunId=${RUN_A}&sourceArtifactId=${ARTIFACT_A}&documentId=${DOC_B}&revision=2`,
        extraction_run_id: RUN_A,
        source_artifact_id: ARTIFACT_A,
        document_id: DOC_B,
        document_revision: 2,
      },
    });

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canLaunch).toBe(true));
    await act(async () => {
      await result.current.launch();
    });
    expect(result.current.handoff).toBeNull();
    expect(window.location.search).not.toContain(`extractionRunId=${RUN_A}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBeNull();
    expect(result.current.error).toMatch(/different workspace document/i);
  });

  it("does not adopt a launch response with the wrong revision", async () => {
    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue(
      launchEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 3,
        sha: "sha-a",
      }),
    );
    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canLaunch).toBe(true));
    await act(async () => {
      await result.current.launch();
    });
    expect(result.current.handoff).toBeNull();
    expect(window.location.search).not.toContain(`extractionRunId=${RUN_A}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBeNull();
    expect(result.current.error).toMatch(/revision/i);
  });

  it("does not adopt a launch response with the wrong source digest", async () => {
    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue(
      launchEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-wrong",
      }),
    );
    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canLaunch).toBe(true));
    await act(async () => {
      await result.current.launch();
    });
    expect(result.current.handoff).toBeNull();
    expect(window.location.search).not.toContain(`extractionRunId=${RUN_A}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBeNull();
    expect(result.current.error).toMatch(/digest/i);
  });

  it("keeps exact run visible but disables Graph Review when status href mismatches", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    const envelope = statusEnvelope({
      runId: RUN_A,
      artifactId: ARTIFACT_A,
      documentId: DOC_A,
      revision: 2,
      sha: "sha-a",
    });
    envelope.graph_review_handoff.href =
      `/build?extractionRunId=${RUN_A}&sourceArtifactId=${ARTIFACT_A}&documentId=${DOC_A}&revision=99`;
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(envelope);

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => {
      expect(result.current.run?.run_id).toBe(RUN_A);
    });
    expect(result.current.handoff).toBeNull();
    expect(result.current.canOpenGraphReview).toBe(false);
    expect(result.current.error).toMatch(/href query identities/i);
  });

  it("keeps exact run id but disables Graph Review when status recovery fails", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    vi.mocked(liveApi.getExtractionRunStatus)
      .mockResolvedValueOnce(
        statusEnvelope({
          runId: RUN_A,
          artifactId: ARTIFACT_A,
          documentId: DOC_A,
          revision: 2,
          sha: "sha-a",
        }),
      )
      .mockRejectedValueOnce(new Error("status unavailable"));

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => {
      expect(result.current.canOpenGraphReview).toBe(true);
    });

    await act(async () => {
      await result.current.refresh();
    });
    expect(result.current.run?.run_id).toBe(RUN_A);
    expect(result.current.handoff).toBeNull();
    expect(result.current.canOpenGraphReview).toBe(false);
    expect(result.current.error).toMatch(/status unavailable/i);
  });

  it("ignores pending refresh A after selecting document B", async () => {
    let releaseA: ((value: ReturnType<typeof statusEnvelope>) => void) | undefined;
    writeCleanLocal(DOC_B, 5, "sha-b");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async (documentId: string) => {
      if (documentId === DOC_A) return snapshotFor(DOC_A, 2, "sha-a");
      return snapshotFor(DOC_B, 5, "sha-b");
    });
    vi.mocked(liveApi.getExtractionRunStatus).mockImplementation(
      () => new Promise((resolve) => {
        releaseA = resolve;
      }),
    );

    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    let selectedDocumentId = DOC_A;
    const { result, rerender } = renderHook(
      ({ documentId }: { documentId: string }) => useBuildExtraction({ documentId }),
      {
        initialProps: { documentId: DOC_A },
        wrapper: ({ children }: { children: ReactNode }) => (
          <BuildCanvasTestProvider documentId={selectedDocumentId}>{children}</BuildCanvasTestProvider>
        ),
      },
    );

    await waitFor(() => expect(releaseA).toBeTypeOf("function"));

    window.history.pushState({}, "", `/build?documentId=${DOC_B}`);
    localStorage.setItem(`dmb.buildExtractionRun.${DOC_B}`, RUN_B);
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(
      statusEnvelope({
        runId: RUN_B,
        artifactId: ARTIFACT_B,
        documentId: DOC_B,
        revision: 5,
        sha: "sha-b",
      }),
    );
    selectedDocumentId = DOC_B;
    rerender({ documentId: DOC_B });

    await waitFor(() => {
      expect(result.current.run?.run_id).toBe(RUN_B);
    });

    await act(async () => {
      releaseA?.(statusEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }));
    });

    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(result.current.handoff?.document_id).toBe(DOC_B);
    expect(window.location.search).not.toContain(RUN_A);
  });

  it("ignores pending launch A after selecting document B", async () => {
    let releaseLaunch: ((value: ReturnType<typeof launchEnvelope>) => void) | undefined;
    writeCleanLocal(DOC_B, 5, "sha-b");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async (documentId: string) => {
      if (documentId === DOC_A) return snapshotFor(DOC_A, 2, "sha-a");
      return snapshotFor(DOC_B, 5, "sha-b");
    });
    vi.mocked(liveApi.launchExtractionRun).mockImplementation(
      () => new Promise((resolve) => {
        releaseLaunch = resolve;
      }),
    );

    let selectedDocumentId = DOC_A;
    const { result, rerender } = renderHook(
      ({ documentId }: { documentId: string }) => useBuildExtraction({ documentId }),
      {
        initialProps: { documentId: DOC_A },
        wrapper: ({ children }: { children: ReactNode }) => (
          <BuildCanvasTestProvider documentId={selectedDocumentId}>{children}</BuildCanvasTestProvider>
        ),
      },
    );
    await waitFor(() => expect(result.current.canLaunch).toBe(true));

    let launchPromise: Promise<void> | undefined;
    act(() => {
      launchPromise = result.current.launch();
    });
    await waitFor(() => expect(releaseLaunch).toBeTypeOf("function"));

    window.history.pushState({}, "", `/build?documentId=${DOC_B}`);
    selectedDocumentId = DOC_B;
    rerender({ documentId: DOC_B });
    await waitFor(() => {
      expect(result.current.snapshot?.record.document_id).toBe(DOC_B);
    });

    await act(async () => {
      releaseLaunch?.(launchEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }));
      await launchPromise;
    });

    expect(window.location.search).not.toContain(`extractionRunId=${RUN_A}`);
    expect(localStorage.getItem(workspaceDocumentStorageKey(DOC_B))).toBeTruthy();
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_B}`)).toBeNull();
    expect(result.current.run?.run_id).not.toBe(RUN_A);
  });

  it("recovers only the selected document stored run id", async () => {
    localStorage.setItem(`dmb.buildExtractionRun.${DOC_A}`, RUN_A);
    localStorage.setItem(`dmb.buildExtractionRun.${DOC_B}`, RUN_B);
    writeCleanLocal(DOC_B, 5, "sha-b");
    window.history.pushState({}, "", `/build?documentId=${DOC_B}`);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      snapshotFor(DOC_B, 5, "sha-b"),
    );
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(
      statusEnvelope({
        runId: RUN_B,
        artifactId: ARTIFACT_B,
        documentId: DOC_B,
        revision: 5,
        sha: "sha-b",
      }),
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_B }), { wrapper: extractionWrapper(DOC_B) });
    await waitFor(() => {
      expect(result.current.run?.run_id).toBe(RUN_B);
    });
    expect(liveApi.getExtractionRunStatus).toHaveBeenCalledWith(RUN_B);
    expect(liveApi.getExtractionRunStatus).not.toHaveBeenCalledWith(RUN_A);
  });

  it("does not lose a pending launch when Refresh is clicked during Extract", async () => {
    let releaseLaunch: ((value: ReturnType<typeof launchEnvelope>) => void) | undefined;
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(
      statusEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }),
    );
    vi.mocked(liveApi.launchExtractionRun).mockImplementation(
      () => new Promise((resolve) => {
        releaseLaunch = resolve;
      }),
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canOpenGraphReview).toBe(true));
    expect(result.current.run?.run_id).toBe(RUN_A);

    let launchPromise: Promise<void> | undefined;
    act(() => {
      launchPromise = result.current.launch();
    });
    await waitFor(() => expect(result.current.launching).toBe(true));
    expect(result.current.canRefresh).toBe(false);
    expect(result.current.canOpenGraphReview).toBe(false);
    expect(result.current.handoff).toBeNull();

    const statusCallsBefore = vi.mocked(liveApi.getExtractionRunStatus).mock.calls.length;
    await act(async () => {
      await result.current.refresh();
    });
    expect(vi.mocked(liveApi.getExtractionRunStatus).mock.calls.length).toBe(statusCallsBefore);
    expect(result.current.launching).toBe(true);

    await act(async () => {
      releaseLaunch?.(launchEnvelope({
        runId: RUN_B,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
        status: "reviewable",
      }));
      await launchPromise;
    });

    expect(result.current.launching).toBe(false);
    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(result.current.handoff?.extraction_run_id).toBe(RUN_B);
    expect(result.current.canOpenGraphReview).toBe(true);
    expect(window.location.search).toContain(`extractionRunId=${RUN_B}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_B);
  });

  it("blocks opening reviewable R1 while R2 launch is pending, then adopts R2", async () => {
    let releaseLaunch: ((value: ReturnType<typeof launchEnvelope>) => void) | undefined;
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(
      statusEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }),
    );
    vi.mocked(liveApi.launchExtractionRun).mockImplementation(
      () => new Promise((resolve) => {
        releaseLaunch = resolve;
      }),
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canOpenGraphReview).toBe(true));

    let launchPromise: Promise<void> | undefined;
    act(() => {
      launchPromise = result.current.launch();
    });
    await waitFor(() => expect(result.current.launching).toBe(true));
    expect(result.current.canOpenGraphReview).toBe(false);
    expect(result.current.canRefresh).toBe(false);

    await act(async () => {
      releaseLaunch?.(launchEnvelope({
        runId: RUN_B,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
        status: "reviewable",
      }));
      await launchPromise;
    });

    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(result.current.canOpenGraphReview).toBe(true);
    expect(result.current.handoff?.href).toContain(RUN_B);
    expect(window.location.search).toContain(`extractionRunId=${RUN_B}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_B);
  });

  it("restores controls and exposes diagnostics when pending launch R2 fails", async () => {
    let releaseLaunch: ((value: ReturnType<typeof launchEnvelope>) => void) | undefined;
    vi.mocked(liveApi.launchExtractionRun).mockImplementation(
      () => new Promise((resolve) => {
        releaseLaunch = resolve;
      }),
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canLaunch).toBe(true));

    let launchPromise: Promise<void> | undefined;
    act(() => {
      launchPromise = result.current.launch();
    });
    await waitFor(() => expect(result.current.launching).toBe(true));

    await act(async () => {
      releaseLaunch?.(launchEnvelope({
        runId: RUN_B,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
        status: "failed",
        failure_kind: "model",
        diagnostics: ["OPENAI_API_KEY missing after loading server env"],
      }));
      await launchPromise;
    });

    expect(result.current.launching).toBe(false);
    expect(result.current.canLaunch).toBe(true);
    expect(result.current.canRefresh).toBe(true);
    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(result.current.run?.status).toBe("failed");
    expect(result.current.canOpenGraphReview).toBe(false);
    expect(result.current.error).toMatch(/Extraction failed/);
    expect(window.location.search).toContain(`extractionRunId=${RUN_B}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_B);
  });

  it("keeps adopted R2 when a pre-Extract refresh resumes after waiting on snapshot", async () => {
    // Refresh no longer reloads workspace snapshots; document authority is canvas-owned.
    // Preserve the race by gating the refresh status fetch the same way as the status suite.
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(
      statusEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }),
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canOpenGraphReview).toBe(true));

    let releaseStatus: ((value: ReturnType<typeof statusEnvelope>) => void) | undefined;
    vi.mocked(liveApi.getExtractionRunStatus).mockImplementation(
      () => new Promise((resolve) => {
        releaseStatus = resolve;
      }),
    );

    let refreshPromise: Promise<void> | undefined;
    act(() => {
      refreshPromise = result.current.refresh();
    });
    await waitFor(() => expect(releaseStatus).toBeTypeOf("function"));

    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue(
      launchEnvelope({
        runId: RUN_B,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
        status: "reviewable",
      }),
    );
    await act(async () => {
      await result.current.launch();
    });

    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(window.location.search).toContain(`extractionRunId=${RUN_B}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_B);

    await act(async () => {
      releaseStatus?.(statusEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }));
      await refreshPromise;
    });

    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(result.current.handoff?.extraction_run_id).toBe(RUN_B);
    expect(window.location.search).toContain(`extractionRunId=${RUN_B}`);
  });

  it("keeps adopted R2 when a pre-Extract refresh resumes after waiting on status", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    let gateStatus = false;
    let releaseStatus: ((value: ReturnType<typeof statusEnvelope>) => void) | undefined;
    vi.mocked(liveApi.getExtractionRunStatus).mockImplementation(
      () => {
        if (!gateStatus) {
          return Promise.resolve(statusEnvelope({
            runId: RUN_A,
            artifactId: ARTIFACT_A,
            documentId: DOC_A,
            revision: 2,
            sha: "sha-a",
          }));
        }
        return new Promise((resolve) => {
          releaseStatus = resolve;
        });
      },
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canOpenGraphReview).toBe(true));

    gateStatus = true;
    let refreshPromise: Promise<void> | undefined;
    act(() => {
      refreshPromise = result.current.refresh();
    });
    await waitFor(() => expect(releaseStatus).toBeTypeOf("function"));

    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue(
      launchEnvelope({
        runId: RUN_B,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
        status: "reviewable",
      }),
    );
    await act(async () => {
      await result.current.launch();
    });

    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_B);

    await act(async () => {
      releaseStatus?.(statusEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
      }));
      await refreshPromise;
    });

    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(result.current.handoff?.extraction_run_id).toBe(RUN_B);
    expect(result.current.canOpenGraphReview).toBe(true);
    expect(result.current.error).toBeNull();
    expect(window.location.search).toContain(`extractionRunId=${RUN_B}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_B);
  });

  it("ignores a stale refresh error after R2 is adopted", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    let gateStatus = false;
    let rejectStatus: ((reason?: unknown) => void) | undefined;
    vi.mocked(liveApi.getExtractionRunStatus).mockImplementation(
      () => {
        if (!gateStatus) {
          return Promise.resolve(statusEnvelope({
            runId: RUN_A,
            artifactId: ARTIFACT_A,
            documentId: DOC_A,
            revision: 2,
            sha: "sha-a",
          }));
        }
        return new Promise((_resolve, reject) => {
          rejectStatus = reject;
        });
      },
    );

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canOpenGraphReview).toBe(true));

    gateStatus = true;
    let refreshPromise: Promise<void> | undefined;
    act(() => {
      refreshPromise = result.current.refresh();
    });
    await waitFor(() => expect(rejectStatus).toBeTypeOf("function"));

    vi.mocked(liveApi.launchExtractionRun).mockResolvedValue(
      launchEnvelope({
        runId: RUN_B,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
        status: "reviewable",
      }),
    );
    await act(async () => {
      await result.current.launch();
    });
    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(result.current.handoff?.extraction_run_id).toBe(RUN_B);

    await act(async () => {
      rejectStatus?.(new Error("stale R1 status unavailable"));
      await refreshPromise;
    });

    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(result.current.handoff?.extraction_run_id).toBe(RUN_B);
    expect(result.current.canOpenGraphReview).toBe(true);
    expect(result.current.error).toBeNull();
    expect(window.location.search).toContain(`extractionRunId=${RUN_B}`);
    expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_B);
  });

  it("rejects a second synchronous launch before the button disables", async () => {
    let launchCalls = 0;
    vi.mocked(liveApi.launchExtractionRun).mockImplementation(async () => {
      launchCalls += 1;
      return launchEnvelope({
        runId: RUN_B,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
        status: "reviewable",
      });
    });

    const { result } = renderHook(() => useBuildExtraction({ documentId: DOC_A }), { wrapper: extractionWrapper(DOC_A) });
    await waitFor(() => expect(result.current.canLaunch).toBe(true));

    await act(async () => {
      const first = result.current.launch();
      const second = result.current.launch();
      await Promise.all([first, second]);
    });

    expect(launchCalls).toBe(1);
    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(window.location.search).toContain(`extractionRunId=${RUN_B}`);
  });
});

function createEditor(initialText: string) {
  let text = initialText;
  return {
    getJSON: vi.fn(() => ({
      type: "doc",
      content: [{ type: "paragraph", content: [{ type: "text", text }] }],
    })),
    editTo(nextText: string) {
      text = nextText;
    },
  } as unknown as Editor & { editTo: (nextText: string) => void };
}

function useBuildSessionAndExtraction(documentId: string) {
  return {
    session: useMarkdownCanvasSession(),
    extraction: useBuildExtraction({ documentId }),
  };
}

describe("Build save/extract command arbitration", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);
    writeCleanLocal(DOC_A, 2, "sha-a");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      snapshotFor(DOC_A, 2, "sha-a"),
    );
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_A,
      title: "Source",
      target_relpath: `out/workspace/worldbuilding/${DOC_A}.md`,
      target_display_path: `out/workspace/worldbuilding/${DOC_A}.md`,
      registry_revision: 2,
      file_exists: true,
      writer_ok: true,
      writer_phase: "prepare",
      writer_confirm_token: "confirm-token",
      writer_diff: "+Source\n",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_A,
      title: "Source",
      target_relpath: `out/workspace/worldbuilding/${DOC_A}.md`,
      target_display_path: `out/workspace/worldbuilding/${DOC_A}.md`,
      registry_revision: 3,
      committed_revision: 3,
      committed_record: snapshotFor(DOC_A, 3, "sha-b").record,
      normalized_content_sha256: "sha-b",
      writer_ok: true,
      bytes_written: 8,
      file_fingerprint: "fp-b",
      diagnostics: [],
    });
  });

  it("refuses Extract while session.saveMarkdown holds document.save", async () => {
    let releasePrepare: ((value: Awaited<ReturnType<typeof liveApi.prepareTiptapMarkdownWrite>>) => void) | undefined;
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockImplementation(
      () => new Promise((resolve) => {
        releasePrepare = resolve;
      }),
    );

    const editor = createEditor("Source");
    const { result } = renderHook(() => useBuildSessionAndExtraction(DOC_A), {
      wrapper: extractionWrapper(DOC_A),
    });
    await waitFor(() => expect(result.current.session.phase).toBe("ready_clean"));
    await waitFor(() => expect(result.current.extraction.canLaunch).toBe(true));

    act(() => {
      result.current.session.setEditor(editor);
      result.current.session.markDirty();
    });

    let savePromise: Promise<void> | undefined;
    act(() => {
      savePromise = result.current.session.saveMarkdown();
    });

    await waitFor(() => {
      expect(result.current.session.activeCommand?.id).toBe(DOCUMENT_SAVE_COMMAND_ID);
    });
    await waitFor(() => {
      expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalled();
    });

    await act(async () => {
      await result.current.extraction.launch();
    });

    expect(liveApi.launchExtractionRun).not.toHaveBeenCalled();
    expect(result.current.extraction.error).toMatch(/conflict|active document command/i);

    await act(async () => {
      releasePrepare?.({
        schema_version: "dmb_tiptap_markdown_write_prepare_v1",
        document_id: DOC_A,
        title: "Source",
        target_relpath: `out/workspace/worldbuilding/${DOC_A}.md`,
        target_display_path: `out/workspace/worldbuilding/${DOC_A}.md`,
        registry_revision: 2,
        file_exists: true,
        writer_ok: true,
        writer_phase: "prepare",
        writer_confirm_token: "confirm-token",
        writer_diff: "+Source\n",
        warnings: [],
        diagnostics: [],
      });
      await savePromise;
    });
  });

  it("does not begin prepare/commit while Extract holds the command host", async () => {
    let releaseLaunch: ((value: ReturnType<typeof launchEnvelope>) => void) | undefined;
    vi.mocked(liveApi.launchExtractionRun).mockImplementation(
      () => new Promise((resolve) => {
        releaseLaunch = resolve;
      }),
    );

    const editor = createEditor("Source");
    const { result } = renderHook(() => useBuildSessionAndExtraction(DOC_A), {
      wrapper: extractionWrapper(DOC_A),
    });
    await waitFor(() => expect(result.current.session.phase).toBe("ready_clean"));
    await waitFor(() => expect(result.current.extraction.canLaunch).toBe(true));

    act(() => {
      result.current.session.setEditor(editor);
    });

    let launchPromise: Promise<void> | undefined;
    act(() => {
      launchPromise = result.current.extraction.launch();
    });
    await waitFor(() => expect(result.current.extraction.launching).toBe(true));
    await waitFor(() => {
      expect(result.current.session.activeCommand?.id).toBe("build.extract");
    });

    act(() => {
      result.current.session.markDirty();
    });
    expect(result.current.session.saveDisabled).toBe(true);

    const prepareBefore = vi.mocked(liveApi.prepareTiptapMarkdownWrite).mock.calls.length;
    await act(async () => {
      await result.current.session.saveMarkdown();
    });
    expect(vi.mocked(liveApi.prepareTiptapMarkdownWrite).mock.calls.length).toBe(prepareBefore);
    expect(liveApi.commitTiptapMarkdownWrite).not.toHaveBeenCalled();

    await act(async () => {
      releaseLaunch?.(launchEnvelope({
        runId: RUN_A,
        artifactId: ARTIFACT_A,
        documentId: DOC_A,
        revision: 2,
        sha: "sha-a",
        status: "reviewable",
      }));
      await launchPromise;
    });
  });
});


describe("Build corrected child adoption", () => {
  const parentHash = "a".repeat(64), childHash = "c".repeat(64), correctionHash = "d".repeat(64);
  beforeEach(() => {
    vi.clearAllMocks(); localStorage.clear();
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    writeCleanLocal(DOC_A, 2, "sha-a");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshotFor(DOC_A, 2, "sha-a"));
  });
  function envelopes() {
    const parent = {...statusEnvelope({runId:RUN_A,artifactId:ARTIFACT_A,documentId:DOC_A,revision:2,sha:"sha-a"})};
    const child = {...statusEnvelope({runId:RUN_B,artifactId:ARTIFACT_A,documentId:DOC_A,revision:2,sha:"sha-a"})};
    Object.assign(parent.run, {components:{candidate_graph:{sha256:parentHash}}});
    Object.assign(child.run, {components:{candidate_graph:{sha256:childHash}},lineage:{parent_run_id:RUN_A,parent_candidate_sha256:parentHash,correction_digest:correctionHash}});
    const receipt = {schema:"dmb_exact_run_evidence_correction_response_v1" as const,runId:RUN_B,parentRunId:RUN_A,
      parentCandidateSha256:parentHash,candidateSha256:childHash,correctionDigest:correctionHash,status:"reviewable" as const};
    return {parent,child,receipt};
  }
  it("adopts only the validated child with one status read",async()=>{
    const {parent,child,receipt}=envelopes();
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValueOnce(parent).mockResolvedValueOnce(child);
    const {result}=renderHook(()=>useBuildExtraction({documentId:DOC_A}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(result.current.handoff).not.toBeNull());
    await act(async()=>{const commit=await result.current.adoptDerivedRun(receipt,correctionHash,()=>true);commit();});
    expect(result.current.run?.run_id).toBe(RUN_B);
    expect(liveApi.getExtractionRunStatus).toHaveBeenCalledTimes(2);
    expect(new URLSearchParams(location.search).get("extractionRunId")).toBe(RUN_B);
  });
  it("rejects a different valid correction before reading or adopting its child",async()=>{
    const {parent,receipt}=envelopes();vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValue(parent);
    const {result}=renderHook(()=>useBuildExtraction({documentId:DOC_A}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(result.current.handoff).not.toBeNull());
    await expect(result.current.adoptDerivedRun(receipt,"e".repeat(64),()=>true)).rejects.toThrow("receipt");
    expect(liveApi.getExtractionRunStatus).toHaveBeenCalledTimes(1);
    expect(result.current.run?.run_id).toBe(RUN_A);
  });
  it.each(["document","revision","digest","profile","lineage","candidate"])("rejects a foreign child %s",async field=>{
    const {parent,child,receipt}=envelopes();
    if(field==="document")child.document_id=DOC_B;
    if(field==="revision")child.document_revision=3;
    if(field==="digest")child.source_content_sha256="other";
    if(field==="profile")child.run.profile_id="other";
    if(field==="lineage")Object.assign(child.run,{lineage:{parent_run_id:"other"}});
    if(field==="candidate")Object.assign(child.run,{components:{candidate_graph:{sha256:"e".repeat(64)}}});
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValueOnce(parent).mockResolvedValueOnce(child);
    const {result}=renderHook(()=>useBuildExtraction({documentId:DOC_A}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(result.current.handoff).not.toBeNull());
    await expect(result.current.adoptDerivedRun(receipt,correctionHash,()=>true)).rejects.toThrow("child");
    expect(result.current.run?.run_id).toBe(RUN_A);
  });
  it("rejects World invalidation while child status is in flight",async()=>{
    const {parent,child,receipt}=envelopes();let resolve!:(v:typeof child)=>void, current=true;
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValueOnce(parent).mockImplementationOnce(()=>new Promise(r=>{resolve=r;}));
    const {result}=renderHook(()=>useBuildExtraction({documentId:DOC_A}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(result.current.handoff).not.toBeNull());
    const outcome=result.current.adoptDerivedRun(receipt,correctionHash,()=>current).catch(e=>e);
    current=false;await act(async()=>{resolve(child);});
    expect(await outcome).toBeInstanceOf(Error);
    expect(result.current.run?.run_id).toBe(RUN_A);
    expect(new URLSearchParams(location.search).get("extractionRunId")).toBe(RUN_A);
  });
});


describe('Build Recap correction and semantic decision adoption',()=>{
  beforeEach(()=>{
    vi.clearAllMocks();localStorage.clear();window.history.pushState({},'',`/build?documentId=${DOC_A}&extractionRunId=${RUN_A}`);
    writeCleanLocal(DOC_A,2,recapSourceHash);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshotFor(DOC_A,2,recapSourceHash));
  });
  function pair(){
    const parent=statusEnvelope({runId:RUN_A,artifactId:ARTIFACT_A,documentId:DOC_A,revision:2,sha:recapSourceHash});
    const child=statusEnvelope({runId:RUN_B,artifactId:ARTIFACT_A,documentId:DOC_A,revision:2,sha:recapSourceHash});
    parent.run={...structuredClone(heldRecapRun),run_id:RUN_A,source_artifact_id:ARTIFACT_A};
    parent.run.components!.candidate_graph.sha256=recapQuoteReceipt.parentCandidateSha256;
    child.run={...structuredClone(heldRecapRun),run_id:RUN_B,source_artifact_id:ARTIFACT_A};
    child.run.lineage!.parent_run_id=RUN_A;
    const receipt={...recapQuoteReceipt,parentRunId:RUN_A,runId:RUN_B};
    return {parent,child,receipt};
  }
  it('stages only the exact held child with one status read before committing URL adoption',async()=>{
    const {parent,child,receipt}=pair();vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValueOnce(parent).mockResolvedValueOnce(child);
    const {result}=renderHook(()=>useBuildExtraction({documentId:DOC_A,worldId:'world-a'}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(result.current.handoff).not.toBeNull());
    const commit=await result.current.adoptDerivedRun(receipt,receipt.correctionDigest,()=>true);
    expect(result.current.run?.run_id).toBe(RUN_A);expect(liveApi.getExtractionRunStatus).toHaveBeenCalledTimes(2);
    act(()=>commit());expect(result.current.run?.run_id).toBe(RUN_B);
    expect((result.current.run!.lineage!.semantic_disposition as Record<string,unknown>).state).toBe('held');
  });
  it('preserves parent run and URL when only corrected run mapping storage fails',async()=>{
    const {parent,child,receipt}=pair();vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValueOnce(parent).mockResolvedValueOnce(child);
    const {result}=renderHook(()=>useBuildExtraction({documentId:DOC_A,worldId:'world-a'}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(result.current.handoff).not.toBeNull());
    const commit=await result.current.adoptDerivedRun(receipt,receipt.correctionDigest,()=>true);
    const original=Storage.prototype.setItem;
    const write=vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(key,value){
      if(key===`dmb.buildExtractionRun.${DOC_A}`)throw new Error('mapping quota failure');
      return original.call(this,key,value);
    });
    try {
      expect(()=>act(()=>commit())).toThrow('mapping quota failure');
      expect(result.current.run?.run_id).toBe(RUN_A);
      expect(new URLSearchParams(location.search).get('extractionRunId')).toBe(RUN_A);
      expect(localStorage.getItem(`dmb.buildExtractionRun.${DOC_A}`)).toBe(RUN_A);
    } finally {write.mockRestore();}
  });
  it.each(['source','index','session','world','basis','derivation'] as const)('rejects a foreign Recap child %s before URL adoption',async field=>{
    const {parent,child,receipt}=pair();
    if(field==='source')child.run.components!.source_artifact.uri='different.md';
    if(field==='index')child.run.components!.source_span_index.sha256='f'.repeat(64);
    if(field==='session')child.run.session_id='session-31';
    if(field==='world')(child.run.lineage!.world_campaign_ingest_context as Record<string,unknown>).managed_world_id='other';
    if(field==='basis')(child.run.lineage!.semantic_disposition as Record<string,unknown>).basis_sha256='f'.repeat(64);
    if(field==='derivation')child.run.lineage!.derivation='different';
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValueOnce(parent).mockResolvedValueOnce(child);
    const {result}=renderHook(()=>useBuildExtraction({documentId:DOC_A,worldId:'world-a'}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(result.current.handoff).not.toBeNull());
    await expect(result.current.adoptDerivedRun(receipt,receipt.correctionDigest,()=>true)).rejects.toThrow();
    expect(new URLSearchParams(location.search).get('extractionRunId')).toBe(RUN_A);
  });
  function decided(){
    const {parent}=pair();parent.run={...structuredClone(heldRecapRun),run_id:RUN_A,source_artifact_id:ARTIFACT_A};
    const next=structuredClone(parent);Object.assign(next.run,{revision:4});
    const receipt={...semanticReceipt,runId:RUN_A};
    Object.assign(next.run.lineage!.semantic_disposition as Record<string,unknown>,{state:receipt.state,
      review_decision_ref:receipt.reviewDecisionRef,reviewer_id:receipt.reviewerId,decided_at:receipt.decidedAt,from_revision:3});
    return {parent,next,receipt};
  }
  it('verifies the exact semantic decision with one status read and stages its adoption',async()=>{
    const {parent,next,receipt}=decided();vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValueOnce(parent).mockResolvedValueOnce(next);
    const {result}=renderHook(()=>useBuildExtraction({documentId:DOC_A,worldId:'world-a'}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(result.current.handoff).not.toBeNull());
    const commit=await result.current.adoptSemanticDecision(receipt,()=>true);
    expect((result.current.run!.lineage!.semantic_disposition as Record<string,unknown>).state).toBe('held');
    act(()=>commit());expect((result.current.run!.lineage!.semantic_disposition as Record<string,unknown>).state).toBe('accepted');
    expect(liveApi.getExtractionRunStatus).toHaveBeenCalledTimes(2);
  });
  it.each(['state','basis_sha256','review_decision_ref','reviewer_id','decided_at'] as const)('refuses a different current semantic %s',async field=>{
    const {parent,next,receipt}=decided();(next.run.lineage!.semantic_disposition as Record<string,unknown>)[field]='different';
    vi.mocked(liveApi.getExtractionRunStatus).mockResolvedValueOnce(parent).mockResolvedValueOnce(next);
    const {result}=renderHook(()=>useBuildExtraction({documentId:DOC_A,worldId:'world-a'}),{wrapper:extractionWrapper(DOC_A)});
    await waitFor(()=>expect(result.current.handoff).not.toBeNull());
    await expect(result.current.adoptSemanticDecision(receipt,()=>true)).rejects.toThrow('decision could not be verified');
  });
});
