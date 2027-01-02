import { createHash } from "node:crypto";
import {createElement} from 'react';
import {TourNavigationRegistry,TourNavigationProvider,type NavigationScope} from '../guidedTour/Navigation';
import * as worldSelection from '../selectedWorld/SelectedWorldContext';
import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, onTestFinished, vi } from "vitest";

import * as liveApi from "../api/liveApi";
import type { NativeWorldSourceAdmissionStatus, WorkspaceDocumentRecord } from "../api/types";
import { navigatePrimaryAppHref } from "../chrome/appNavigation";
import { rememberBuildArticle } from "./buildDocumentNavigation";
import { writeBuildLastCampaignId } from "./buildBareEntryCampaign";
import { useBuildWorkspaceDocumentController } from "./useBuildWorkspaceDocumentController";

vi.mock("../api/liveApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/liveApi")>();
  return {
    ...actual,
    getCommittedPageSnapshot: vi.fn(),
    getWorkspaceDocumentSnapshot: vi.fn(),
    admitNativeWorldSource: vi.fn(),
    listWorkspacePageInventory: vi.fn(),
    listWorldContainers: vi.fn(),
    createWorldContainer: vi.fn(),
    createWorkspaceDocument: vi.fn(),
    prepareTiptapMarkdownWrite: vi.fn(),
    commitTiptapMarkdownWrite: vi.fn(),
    updateWorkspaceDocumentMetadata: vi.fn(),
  };
});

const DOC_A = "11111111-1111-4111-8111-111111111111";
const DOC_B = "22222222-2222-4222-8222-222222222222";

const GLASS_ORCHARD_WORLD = {
  schema_version: "dmb_world_container_record_v1" as const,
  world_id: "the-glass-orchard",
  name: "The Glass Orchard",
  source_root_relpath: "corpus/the-glass-orchard-markdown",
  created_at: "2026-07-22T00:00:00Z",
};

function buildRecord(
  documentId: string,
  overrides: Partial<WorkspaceDocumentRecord> = {},
): WorkspaceDocumentRecord {
  return {
    schema_version: "dmb_workspace_document_record_v1",
    document_id: documentId,
    title: `Source ${documentId.slice(0, 4)}`,
    campaign_id: "longmont-c1",
    target_session: null,
    kind: "worldbuilding_source",
    target_relpath: `out/workspace/worldbuilding/${documentId}.md`,
    status: "active",
    content_status: "draft",
    revision: 1,
    created_at: "2026-07-22T00:00:00Z",
    updated_at: "2026-07-22T00:00:00Z",
    source_domain: "worldbuilding",
    document_class: "lore",
    authority_state: "draft",
    visibility_state: "internal",
    ...overrides,
  };
}

function mockSnapshot(
  documentId: string,
  overrides: Partial<WorkspaceDocumentRecord> = {},
  snapshotOverrides: {
    markdown?: string;
    file_exists?: boolean;
  } = {},
) {
  const record = buildRecord(documentId, overrides);
  return {
    schema_version: "dmb_workspace_document_snapshot_v1" as const,
    record,
    markdown: snapshotOverrides.markdown ?? "",
    content_sha256: "a".repeat(64),
    file_fingerprint: "absent" as const,
    file_exists: snapshotOverrides.file_exists ?? false,
    loaded_revision: record.revision,
  };
}

function markdownDigest(markdown: string): string {
  return createHash("sha256").update(markdown, "utf8").digest("hex");
}

async function waitForWorldDocumentUrl(worldId: string, documentId: string) {
  await waitFor(() => {
    const params = new URLSearchParams(window.location.search);
    expect(params.get("world")).toBe(worldId);
    expect(params.get("documentId")).toBe(documentId);
  });
}

describe("useBuildWorkspaceDocumentController", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(id => liveApi.getCommittedPageSnapshot(id));
    vi.mocked(liveApi.admitNativeWorldSource).mockResolvedValue(
      {} as NativeWorldSourceAdmissionStatus,
    );
    localStorage.clear();
    sessionStorage.clear();
    window.history.pushState({}, "", "/build");
    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({ campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
      schema_version: "dmb_workspace_document_registry_v1",
      records: [buildRecord(DOC_A), buildRecord(DOC_B, { campaign_id: "longmont-c2" })],
    });
    vi.mocked(liveApi.listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [],
    });
    vi.mocked(liveApi.updateWorkspaceDocumentMetadata).mockImplementation(
      async (documentId, request) =>
        buildRecord(documentId, {
          title: request.title ?? `Source ${documentId.slice(0, 4)}`,
          revision: (request.expected_revision ?? 1) + 1,
        }),
    );
  });

  it.each([null, "longmont-c2"])("loads a Page in its owning World without using campaign tag %s for admission", async campaign_id => {
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({kind:"managed", worldId:"world", name:"World", documentId:DOC_A});
    try {
      vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(mockSnapshot(DOC_A, {world_id:"world", campaign_id}));
      window.history.replaceState({}, "", `/build?world=world&documentId=${DOC_A}#dmb-ref:graph-node:ent:gate`);
      const {result} = renderHook(() => useBuildWorkspaceDocumentController());
      await waitFor(() => expect(result.current.loadStatus).toBe("ready"));
      expect(result.current.activeRecord?.campaign_id).toBe(campaign_id);
      expect(window.location.hash).toBe("#dmb-ref:graph-node:ent:gate");
      expect(liveApi.listWorkspacePageInventory).not.toHaveBeenCalled();
      expect(liveApi.admitNativeWorldSource).not.toHaveBeenCalled();
    } finally { selected.mockRestore(); }
  });

  it("opens a saved World Page without inventory and shares its first requested read", async ({onTestFinished}) => {
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({
      kind:"managed", worldId:"world", name:"World", documentId:DOC_A,
    });
    onTestFinished(() => selected.mockRestore());
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(mockSnapshot(DOC_A, {world_id:"world"}));
    window.history.replaceState({}, "", `/build?world=world&documentId=${DOC_A}`);
    const {result} = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeDocumentId).toBe(DOC_A));
    expect(liveApi.listWorkspacePageInventory).not.toHaveBeenCalled();

    act(() => {
      result.current.loadDocuments();
      result.current.loadDocuments();
    });
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));
    act(() => result.current.loadDocuments());
    expect(liveApi.listWorkspacePageInventory).toHaveBeenCalledExactlyOnceWith({worldId:"world"}, undefined);
  });

  it.each(["", `&documentId=${DOC_B}`])(
    "leaves Build without a Page or inventory read for the next surface (%s)",
    async selection => {
      const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({
        kind:"managed", worldId:"world", name:"World", documentId:DOC_A,
      });
      onTestFinished(() => selected.mockRestore());
      const snapshots = vi.mocked(liveApi.getWorkspaceDocumentSnapshot);
      snapshots.mockImplementation(async id => mockSnapshot(id, {world_id:"world"}));
      window.history.replaceState({}, "", `/build?world=world&documentId=${DOC_A}`);
      const {result} = renderHook(() => useBuildWorkspaceDocumentController());
      await waitFor(() => expect(result.current.activeDocumentId).toBe(DOC_A));
      snapshots.mockClear();

      await act(async () => navigatePrimaryAppHref(`/adventure?world=world${selection}`));
      expect(window.location.pathname).toBe("/adventure");
      expect(snapshots).not.toHaveBeenCalled();
      expect(liveApi.listWorkspacePageInventory).not.toHaveBeenCalled();

      await act(async () => navigatePrimaryAppHref(`/build?world=world&documentId=${DOC_B}`));
      expect(result.current.activeDocumentId).toBe(DOC_B);
      expect(snapshots).toHaveBeenCalledExactlyOnceWith(DOC_B);
      expect(liveApi.listWorkspacePageInventory).not.toHaveBeenCalled();
      act(() => result.current.loadDocuments());
      await waitFor(() => expect(result.current.listStatus).toBe("ready"));
      expect(liveApi.listWorkspacePageInventory).toHaveBeenCalledExactlyOnceWith({worldId:"world"}, undefined);
    },
  );

  it("lets only the current surface commit a late Build history read", async ({onTestFinished}) => {
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({
      kind:"managed", worldId:"world", name:"World", documentId:DOC_A,
    });
    onTestFinished(() => selected.mockRestore());
    const snapshots = vi.mocked(liveApi.getWorkspaceDocumentSnapshot);
    snapshots.mockResolvedValueOnce(mockSnapshot(DOC_A, {world_id:"world"}));
    window.history.replaceState({}, "", `/build?world=world&documentId=${DOC_A}`);
    const {result} = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeDocumentId).toBe(DOC_A));

    let finish!: () => void;
    snapshots.mockImplementationOnce(() => new Promise(resolve => {
      finish = () => resolve(mockSnapshot(DOC_B, {world_id:"world"}));
    }));
    act(() => navigatePrimaryAppHref(`/build?world=world&documentId=${DOC_B}`, {allowBuildTargetChange:true}));
    expect(snapshots).toHaveBeenLastCalledWith(DOC_B);
    act(() => navigatePrimaryAppHref("/adventure?world=world"));
    await act(async () => finish());

    expect(result.current.activeDocumentId).toBe(DOC_A);
    expect(window.location.pathname).toBe("/adventure");
    expect(liveApi.listWorkspacePageInventory).not.toHaveBeenCalled();
  });

  it("keeps a late inventory response from the previously selected World out of the picker", async ({onTestFinished}) => {
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({
      kind:"managed", worldId:"first", name:"First", documentId:DOC_A,
    });
    onTestFinished(() => selected.mockRestore());
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async id =>
      mockSnapshot(id, {world_id:id === DOC_A ? "first" : "second"}));
    window.history.replaceState({}, "", `/build?world=first&documentId=${DOC_A}`);
    const first = {schema_version:"dmb_workspace_document_registry_v1" as const,
      campaign_tags:["longmont-c1"], next_before_updated_at:null, next_before_document_id:null,
      records:[buildRecord(DOC_A,{world_id:"first"})]};
    let finishFirst!: () => void;
    const inventory = vi.mocked(liveApi.listWorkspacePageInventory).mockReturnValueOnce(new Promise(resolve => {
      finishFirst = () => resolve(first);
    })).mockResolvedValue({...first, campaign_tags:[], records:[buildRecord(DOC_B,{world_id:"second"})]});

    const {result, rerender} = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeDocumentId).toBe(DOC_A));
    act(() => result.current.loadDocuments());
    expect(inventory).toHaveBeenCalledExactlyOnceWith({worldId:"first"}, undefined);

    selected.mockReturnValue({kind:"managed", worldId:"second", name:"Second", documentId:DOC_B});
    window.history.replaceState({}, "", `/build?world=second&documentId=${DOC_B}`);
    rerender();
    await waitFor(() => expect(result.current.activeDocumentId).toBe(DOC_B));
    expect(result.current.documents).toBeNull();
    act(() => result.current.loadDocuments());
    await waitFor(() => expect(result.current.documents?.[0].document_id).toBe(DOC_B));
    await act(async () => finishFirst());
    expect(result.current.documents?.map(page => page.document_id)).toEqual([DOC_B]);
    expect(inventory).toHaveBeenCalledTimes(2);
  });

  it("uses the admitted Page on entry and reads it fresh on a subsequent history event", async ({ onTestFinished }) => {
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({
      kind: "managed", worldId: "world", name: "World", documentId: DOC_A,
    });
    const entry = mockSnapshot(DOC_A, { world_id: "world", title: "Admitted Page" });
    const admitted = vi.spyOn(worldSelection, "useAdmittedBuildSnapshot").mockReturnValue(entry);
    onTestFinished(() => { selected.mockRestore(); admitted.mockRestore(); });
    window.history.replaceState({}, "", `/build?world=world&documentId=${DOC_A}`);
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.initialEditorSnapshot).toBe(entry));
    expect(liveApi.getWorkspaceDocumentSnapshot).not.toHaveBeenCalled();

    const fresh = mockSnapshot(DOC_A, { world_id: "world", title: "Current Page", revision: 2 });
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValueOnce(fresh);
    act(() => window.dispatchEvent(new PopStateEvent("popstate")));
    await waitFor(() => expect(result.current.initialEditorSnapshot).toBe(fresh));
    expect(liveApi.getWorkspaceDocumentSnapshot).toHaveBeenCalledExactlyOnceWith(DOC_A);
  });

  it("uses the selected World immediately and discovers other destinations only on demand", async ({ onTestFinished }) => {
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({
      kind: "managed", worldId: "world", name: "World", documentId: DOC_A,
    });
    onTestFinished(() => selected.mockRestore());
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(mockSnapshot(DOC_A, {world_id: "world"}));
    window.history.replaceState({}, "", `/build?world=world&documentId=${DOC_A}`);
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeDocumentId).toBe(DOC_A));
    expect(liveApi.listWorkspacePageInventory).not.toHaveBeenCalled();
    expect(liveApi.listWorldContainers).not.toHaveBeenCalled();
    expect(result.current.suggestedDestinationValue).toBe("world:world");

    vi.mocked(liveApi.listWorldContainers).mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce({
      schema_version: "dmb_world_container_registry_v1",
      records: [GLASS_ORCHARD_WORLD, {...GLASS_ORCHARD_WORLD, world_id: "world", name: "World"}],
    });
    await act(async () => { await result.current.loadDestinationOptions?.(); });
    expect(result.current.suggestedDestinationValue).toBe("world:world");
    await act(async () => { await result.current.loadDestinationOptions?.(); });
    expect(result.current.destinationOptions.filter(option => option.kind === "world").map(option => option.worldId))
      .toEqual(["world", GLASS_ORCHARD_WORLD.world_id]);
    expect(result.current.suggestedDestinationValue).toBe("world:world");
    expect(result.current.loadDestinationOptions).toBeUndefined();
    expect(liveApi.listWorkspacePageInventory).toHaveBeenCalledExactlyOnceWith({worldId:"world"}, undefined);
    expect(liveApi.listWorldContainers).toHaveBeenCalledTimes(2);
  });

  it("shares pending destination discovery and ignores results after a World change", async ({ onTestFinished }) => {
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({
      kind: "managed", worldId: "first", name: "First", documentId: null,
    });
    onTestFinished(() => selected.mockRestore());
    let finish!: () => void;
    vi.mocked(liveApi.listWorldContainers).mockImplementationOnce(() => new Promise(resolve => {
      finish = () => resolve({schema_version: "dmb_world_container_registry_v1", records: [GLASS_ORCHARD_WORLD]});
    }));
    const { result, rerender } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));
    result.current.loadDestinationOptions?.();
    result.current.loadDestinationOptions?.();
    expect(liveApi.listWorldContainers).toHaveBeenCalledTimes(1);
    const [signal] = vi.mocked(liveApi.listWorldContainers).mock.calls[0];
    selected.mockReturnValue({kind: "managed", worldId: "second", name: "Second", documentId: null});
    rerender();
    expect(signal?.aborted).toBe(true);
    await act(async () => finish());
    expect(result.current.destinationOptions.filter(option => option.kind === "world").map(option => option.worldId))
      .toEqual(["second"]);
  });

  it.each(["eldyrwild", "longmont-c2"])("shows one destination per World and campaign pair in %s", async (worldId) => {
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({
      kind: "managed", worldId, name: "Selected World", documentId: DOC_A,
    });
    try {
      vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(
        mockSnapshot(DOC_A, {world_id: worldId, campaign_id: worldId}),
      );
      window.history.replaceState({}, "", `/build?world=${worldId}&documentId=${DOC_A}`);
      const {result} = renderHook(() => useBuildWorkspaceDocumentController());
      await waitFor(() => expect(result.current.loadStatus).toBe("ready"));
      expect(result.current.destinationOptions.map(option => [option.value, option.worldId])).toEqual([
        ["campaign:longmont-c1", "eldyrwild"],
        ["campaign:longmont-c2", "eldyrwild"],
        [`world:${worldId}`, worldId],
      ]);
      expect(result.current.suggestedDestinationValue).toBe(`world:${worldId}`);
    } finally {
      selected.mockRestore();
    }
  });

  it("rejects a Page owned by another World even when its campaign tag matches", async () => {
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({kind:"managed",worldId:"world",name:"World",documentId:DOC_A});
    try {
      vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(mockSnapshot(DOC_A,{world_id:"other",campaign_id:"world"}));
      window.history.replaceState({},"",`/build?world=world&documentId=${DOC_A}`);
      const {result}=renderHook(()=>useBuildWorkspaceDocumentController());
      await waitFor(()=>expect(result.current.loadStatus).toBe("error"));
      expect(result.current.activeRecord).toBeNull();
    } finally { selected.mockRestore(); }
  });

  it("starts empty on bare /build without creating", async () => {
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());

    await waitFor(() => {
      expect(result.current.loadStatus).toBe("empty");
    });
    expect(result.current.activeRecord).toBeNull();
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
  });

  it("reopens the last successfully opened article on bare Build entry", async () => {
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(mockSnapshot(DOC_A));
    window.history.replaceState({}, "", `/build?documentId=${DOC_A}`);
    const first = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(first.result.current.activeRecord?.document_id).toBe(DOC_A));
    first.unmount();

    window.history.replaceState({}, "", "/build");
    vi.mocked(liveApi.getCommittedPageSnapshot).mockClear();
    const renderedStatuses: string[] = [];
    const resumed = renderHook(() => {
      const controller = useBuildWorkspaceDocumentController();
      renderedStatuses.push(controller.loadStatus);
      return controller;
    });
    expect(renderedStatuses[0]).toBe("loading");
    await waitFor(() => expect(resumed.result.current.activeRecord?.document_id).toBe(DOC_A));
    expect(liveApi.getCommittedPageSnapshot).toHaveBeenCalledExactlyOnceWith(DOC_A);
    expect(new URLSearchParams(window.location.search).get("documentId")).toBe(DOC_A);
  });

  it("does not replace an explicit article with a remembered article", async () => {
    rememberBuildArticle(null, DOC_A);
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(mockSnapshot(DOC_B));
    window.history.replaceState({}, "", `/build?documentId=${DOC_B}`);
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_B));
    expect(liveApi.getCommittedPageSnapshot).toHaveBeenCalledExactlyOnceWith(DOC_B);
  });

  it.each(["campaign=longmont-c2", "campaigns=", "campaigns=longmont-c1,longmont-c2"])(
    "keeps explicit Build campaign scope %s",
    async query => {
      rememberBuildArticle(null, DOC_A);
      window.history.replaceState({}, "", `/build?${query}`);
      const { result } = renderHook(() => useBuildWorkspaceDocumentController());
      await waitFor(() => expect(result.current.listStatus).toBe("ready"));
      expect(result.current.loadStatus).toBe("empty");
      expect(window.location.search).toBe(`?${query}`);
      expect(liveApi.getCommittedPageSnapshot).not.toHaveBeenCalled();
    },
  );

  it("falls back to the picker when the remembered article is unavailable", async () => {
    rememberBuildArticle(null, DOC_A);
    vi.mocked(liveApi.getCommittedPageSnapshot).mockRejectedValue(new Error("Unavailable"));
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));
    expect(result.current.loadStatus).toBe("empty");
    expect(result.current.activeRecord).toBeNull();
    expect(window.location.search).toBe("");
  });

  it("does not restore another World's remembered article", async () => {
    rememberBuildArticle("other-world", DOC_A);
    const selected = vi.spyOn(worldSelection, "useSelectedWorld").mockReturnValue({
      kind: "managed", worldId: "world", name: "World", documentId: null,
    });
    try {
      const { result } = renderHook(() => useBuildWorkspaceDocumentController());
      await waitFor(() => expect(result.current.listStatus).toBe("ready"));
      expect(result.current.loadStatus).toBe("empty");
      expect(liveApi.getCommittedPageSnapshot).not.toHaveBeenCalled();
    } finally {
      selected.mockRestore();
    }
  });

  it("lists worldbuilding sources across campaigns", async () => {
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());

    await waitFor(() => {
      expect(result.current.listStatus).toBe("ready");
    });
    expect(liveApi.listWorkspacePageInventory).toHaveBeenCalledWith({worldId: undefined}, undefined);
    expect(result.current.documents).toHaveLength(2);
    expect(liveApi.listWorkspacePageInventory).toHaveBeenCalledTimes(1);
  });

  it.each([true, false])("opens a saved document before starting lists (found: %s)", async (found) => {
    let resolve!: (value: ReturnType<typeof mockSnapshot>) => void;
    let reject!: (reason: Error) => void;
    const snapshot = new Promise<ReturnType<typeof mockSnapshot>>((accept, fail) => {
      resolve = accept;
      reject = fail;
    });
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockReturnValueOnce(snapshot);
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    expect(liveApi.getWorkspaceDocumentSnapshot).toHaveBeenCalledWith(DOC_A);
    expect(liveApi.listWorkspacePageInventory).not.toHaveBeenCalled();
    expect(liveApi.listWorldContainers).not.toHaveBeenCalled();

    await act(async () => {
      if (found) resolve(mockSnapshot(DOC_A));
      else reject(new Error("Unavailable"));
    });
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));
    expect(result.current.loadStatus).toBe(found ? "ready" : "error");
    expect(liveApi.listWorkspacePageInventory).toHaveBeenCalledTimes(1);
    expect(liveApi.listWorldContainers).toHaveBeenCalledTimes(1);
  });

  it("starts lists when history leaves a pending deep link for blank Build", async () => {
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockReturnValueOnce(new Promise(() => {}));
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    expect(liveApi.listWorkspacePageInventory).not.toHaveBeenCalled();

    act(() => {
      window.history.replaceState({}, "", "/build");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });

    await waitFor(() => expect(result.current.listStatus).toBe("ready"));
    expect(result.current.loadStatus).toBe("empty");
    expect(liveApi.listWorkspacePageInventory).toHaveBeenCalledTimes(1);
    expect(liveApi.listWorldContainers).toHaveBeenCalledTimes(1);
  });

  it("admits document from URL and canonicalizes campaign", async () => {
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(
      mockSnapshot(DOC_A, { campaign_id: "longmont-c1" }),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&campaign=longmont-c2`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());

    await waitFor(() => {
      expect(result.current.loadStatus).toBe("ready");
    });
    expect(result.current.activeRecord?.document_id).toBe(DOC_A);
    expect(new URLSearchParams(window.location.search).get("campaign")).toBe("longmont-c1");
    expect(liveApi.listWorkspacePageInventory).toHaveBeenCalledTimes(1);
  });

  it("selectDocument switches after successful resolve", async () => {
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    act(() => {
      result.current.selectDocument(DOC_B);
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
  });

  it("failed switch keeps document A and sets switchError", async () => {
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) => {
      if (id === DOC_B) throw new Error("missing");
      return mockSnapshot(id);
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    act(() => {
      result.current.selectDocument(DOC_B);
    });

    await waitFor(() => {
      expect(result.current.switchError).toMatch(/Could not open that source/i);
    });
    expect(result.current.activeRecord?.document_id).toBe(DOC_A);
  });

  it("stale generation does not clobber a newer selection", async () => {
    let resolveB: ((value: ReturnType<typeof mockSnapshot>) => void) | null = null;
    const deferredB = new Promise<ReturnType<typeof mockSnapshot>>((resolve) => {
      resolveB = resolve;
    });

    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) => {
      if (id === DOC_B) return deferredB;
      return mockSnapshot(id);
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    act(() => {
      result.current.selectDocument(DOC_B);
    });
    act(() => {
      result.current.selectDocument(DOC_A);
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_A);
    });

    await act(async () => {
      resolveB?.(mockSnapshot(DOC_B));
      await Promise.resolve();
    });

    expect(result.current.activeRecord?.document_id).toBe(DOC_A);
  });

  it("createDocument performs one POST then activates", async () => {
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(
      buildRecord(DOC_B, { title: "Ironveil Property", campaign_id: "longmont-c2" }),
    );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, { title: "Ironveil Property", campaign_id: "longmont-c2" }),
    );

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.createDocument({
        title: "Ironveil Property",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
      });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Ironveil Property",
        campaign_id: "longmont-c2",
        kind: "worldbuilding_source",
        world_id: "eldyrwild",
      }),
    );
    expect(liveApi.listWorldContainers).toHaveBeenCalledTimes(1);
  });

  it("rejects create campaigns outside admissible Build scope without POSTing", async () => {
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.createDocument({
        title: "Foreign",
        destination: { kind: "campaign", campaignId: "unknown-scope" },
      });
    });

    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    expect(result.current.createError).toMatch(/Choose a campaign/i);
  });

  it("appends later source pages and keeps campaign destinations from page one", async () => {
    const inventory = vi.mocked(liveApi.listWorkspacePageInventory);
    const cursor = "2026-01-01T00:00:00.123456Z";
    inventory.mockImplementation(async (_filters, before) => before ? {
      schema_version: "dmb_workspace_document_registry_v1",
      campaign_tags: null,
      next_before_updated_at: null,
      next_before_document_id: null,
      records: [buildRecord(DOC_B)],
    } : {
      schema_version: "dmb_workspace_document_registry_v1",
      campaign_tags: ["eldyrwild"],
      next_before_updated_at: cursor,
      next_before_document_id: DOC_A,
      records: [buildRecord(DOC_A)],
    });
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.hasMoreDocuments).toBe(true));
    expect(result.current.documents?.map(record => record.document_id)).toEqual([DOC_A]);
    expect(result.current.destinationOptions).toContainEqual(expect.objectContaining({ value: "campaign:eldyrwild" }));
    act(() => result.current.loadMoreDocuments());
    await waitFor(() => expect(result.current.documents?.map(record => record.document_id)).toEqual([DOC_A, DOC_B]));
    expect(inventory).toHaveBeenLastCalledWith({worldId: undefined}, {updatedAt: cursor, documentId: DOC_A});
    expect(result.current.hasMoreDocuments).toBe(false);
    expect(result.current.destinationOptions).toContainEqual(expect.objectContaining({ value: "campaign:eldyrwild" }));
  });

  it("allows create into an admissible loadable campaign such as eldyrwild", async () => {
    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({ campaign_tags: ["eldyrwild"], next_before_updated_at: null, next_before_document_id: null,
      schema_version: "dmb_workspace_document_registry_v1",
      records: [
        buildRecord(DOC_A),
        buildRecord(DOC_B, { campaign_id: "eldyrwild", title: "Eldyrwild Source" }),
      ],
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(
      buildRecord("33333333-3333-4333-8333-333333333333", {
        title: "Eldyrwild Lore",
        campaign_id: "eldyrwild",
      }),
    );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, { title: "Eldyrwild Lore", campaign_id: "eldyrwild" }),
    );

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));
    expect(result.current.destinationOptions).toContainEqual(expect.objectContaining({ kind: "campaign", campaignId: "eldyrwild", value: "campaign:eldyrwild" }));

    await act(async () => {
      result.current.createDocument({
        title: "Eldyrwild Lore",
        destination: { kind: "campaign", campaignId: "eldyrwild" },
      });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.campaign_id).toBe("eldyrwild");
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Eldyrwild Lore",
        campaign_id: "eldyrwild",
        kind: "worldbuilding_source",
      }),
    );
  });

  it("suggests admitted loadable campaigns for New Source prefill", async () => {
    writeBuildLastCampaignId("longmont-c2");
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(
      mockSnapshot(DOC_A, { campaign_id: "eldyrwild" }),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&campaign=`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    expect(result.current.destinationOptions).toContainEqual(expect.objectContaining({ kind: "campaign", campaignId: "eldyrwild", value: "campaign:eldyrwild" }));
    expect(result.current.suggestedCreateCampaignId).toBe("eldyrwild");
  });

  it("does not suggest campaigns outside creatable choices on blank campaign=", async () => {
    writeBuildLastCampaignId("longmont-c2");
    window.history.pushState({}, "", "/build?campaign=");

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    expect(result.current.suggestedCreateCampaignId).toBeNull();
  });

  it("allocates a separate document for a fresh import after page activation failed", async () => {
    const destination = {kind:"campaign" as const,campaignId:"longmont-c2"};
    const create = vi.mocked(liveApi.createWorkspaceDocument)
      .mockResolvedValueOnce(buildRecord(DOC_A,{title:"Keeper",campaign_id:"longmont-c2"}))
      .mockResolvedValueOnce(buildRecord(DOC_B,{title:"Imported",campaign_id:"longmont-c2"}));
    vi.mocked(liveApi.getCommittedPageSnapshot).mockRejectedValueOnce(new Error("activation failed"));
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockRejectedValueOnce(new Error("stop after prepare"));
    const {result} = renderHook(()=>useBuildWorkspaceDocumentController());
    await waitFor(()=>expect(result.current.listStatus).toBe("ready"));
    await act(async()=>result.current.createDocument({title:"Keeper",destination}));
    await waitFor(()=>expect(result.current.activationError).toMatch(/activation failed/));
    await act(async()=>result.current.importSourceDocument({title:"Imported",destination,markdown:"New notes"}));
    await waitFor(()=>expect(create).toHaveBeenCalledTimes(2));
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(expect.objectContaining({document_id:DOC_B}));
  });

  it("activation failure retains A; Retry Open B does not POST again", async () => {
    let bAttempts = 0;
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(
      buildRecord(DOC_B, { title: "Ironveil Property", campaign_id: "longmont-c2" }),
    );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) => {
      if (id === DOC_B) {
        bAttempts += 1;
        if (bAttempts === 1) throw new Error("activation failed");
        return mockSnapshot(DOC_B, { title: "Ironveil Property", campaign_id: "longmont-c2" });
      }
      return mockSnapshot(id);
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    await act(async () => {
      result.current.createDocument({
        title: "Ironveil Property",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
      });
    });

    await waitFor(() => {
      expect(result.current.activationError).toMatch(/activation failed|Failed to open/i);
    });
    expect(result.current.activeRecord?.document_id).toBe(DOC_A);
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);

    await act(async () => {
      result.current.retryCreatedDocument();
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
    expect(result.current.activationError).toBeNull();
  });

  it("superseded create does not activate after later navigation", async () => {
    let resolveCreate:
      | ((value: WorkspaceDocumentRecord) => void)
      | null = null;
    vi.mocked(liveApi.createWorkspaceDocument).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveCreate = resolve;
        }),
    );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    await act(async () => {
      result.current.createDocument({
        title: "Pending",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
      });
    });

    act(() => {
      result.current.selectDocument(DOC_B);
    });
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_B));

    await act(async () => {
      resolveCreate?.(buildRecord(DOC_A, { title: "Pending", campaign_id: "longmont-c2", document_id: "33333333-3333-4333-8333-333333333333" }));
      await Promise.resolve();
    });

    expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
  });

  it("history.back restores A; failed history target keeps A and restores URL", async () => {
    const DOC_C = "33333333-3333-4333-8333-333333333333";
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) => {
      if (id === DOC_C) throw new Error("gone");
      return mockSnapshot(id);
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_A}&campaign=longmont-c1`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    act(() => {
      result.current.selectDocument(DOC_B);
    });
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_B));

    await act(async () => {
      const popped = new Promise<void>((resolve) => {
        window.addEventListener("popstate", () => resolve(), { once: true });
      });
      window.history.back();
      await popped;
    });
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));
    expect(new URLSearchParams(window.location.search).get("documentId")).toBe(DOC_A);

    await act(async () => {
      const popped = new Promise<void>((resolve) => {
        window.addEventListener("popstate", () => resolve(), { once: true });
      });
      window.history.forward();
      await popped;
    });
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_B));

    // Corrupt forward target in history by replacing current entry, then back to A, then
    // forward into a missing document — A must remain and URL must be restored.
    window.history.pushState({}, "", `/build?documentId=${DOC_C}&campaign=longmont-c1`);
    await act(async () => {
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    await waitFor(() => {
      expect(result.current.switchError).toMatch(/Could not open that source/i);
    });
    expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    expect(new URLSearchParams(window.location.search).get("documentId")).toBe(DOC_B);
  });

  it("does not expose documentId for Canvas until admission completes", async () => {
    let resolveSnapshot: ((value: ReturnType<typeof mockSnapshot>) => void) | null = null;
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveSnapshot = resolve;
        }),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.loadStatus).toBe("loading"));
    expect(result.current.activeDocumentId).toBeNull();
    expect(result.current.activeRecord).toBeNull();

    await act(async () => {
      resolveSnapshot?.(mockSnapshot(DOC_A));
      await Promise.resolve();
    });
    await waitFor(() => expect(result.current.activeDocumentId).toBe(DOC_A));
  });

  it("rejects direct-link discarded records without mounting Canvas", async () => {
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(
      mockSnapshot(DOC_A, { status: "discarded" }),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.loadStatus).toBe("error"));
    expect(result.current.activeDocumentId).toBeNull();
    expect(result.current.activeRecord).toBeNull();
  });

  it("rejects direct-link non-worldbuilding records without mounting Canvas", async () => {
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(
      mockSnapshot(DOC_A, { kind: "plan", target_relpath: "out/workspace/plan/x.md" }),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.loadStatus).toBe("error"));
    expect(result.current.activeDocumentId).toBeNull();
    expect(result.current.activeRecord).toBeNull();
  });

  it.each([true, false])("opens imported Markdown while admission is pending (valid receipt %s)", async validReceipt => {
    const markdown = "# Hesta’s apothecary\r\n\r\n| a | b |\r\n";
    const digest = markdownDigest(markdown);
    vi.mocked(liveApi.admitNativeWorldSource).mockReturnValueOnce(new Promise(() => {}));
    const imported = buildRecord(DOC_B, {
      title: "Hesta's Apothecary",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      target_relpath: `corpus/eldyrwild-markdown/_dungeonbuddy/sources/${DOC_B}/source.md`,
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(imported);
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...imported, content_status: "committed", revision: 2 },
      normalized_content_sha256: validReceipt ? digest : "0".repeat(64),
      writer_ok: true,
      diagnostics: [],
    });
    const snapshot = {
      ...mockSnapshot(DOC_B, { ...imported, content_status: "committed", revision: 2 }, { markdown }),
      content_sha256: digest,
    };
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(snapshot);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.importSourceDocument({
        title: "Hesta's Apothecary",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown,
      });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
      expect(result.current.creating).toBe(false);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({
        document_id: DOC_B,
        write_mode: "source_import",
      }),
    );
    expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({
        document_id: DOC_B,
        write_mode: "source_import",
      }),
    );
    expect(liveApi.admitNativeWorldSource).toHaveBeenCalledWith(
      DOC_B,
      2,
      digest,
    );
    expect(liveApi.getCommittedPageSnapshot).toHaveBeenCalledTimes(validReceipt ? 0 : 1);
    expect(liveApi.getWorkspaceDocumentSnapshot).toHaveBeenCalledExactlyOnceWith(DOC_B);
    expect(result.current.initialEditorSnapshot).toBe(snapshot);
    expect(liveApi.listWorldContainers).toHaveBeenCalledTimes(1);
  });

  it("failed import retains created record and retry does not POST again", async () => {
    const imported = buildRecord(DOC_B, {
      title: "Retry Source",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(imported);
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockRejectedValue(new Error("prepare failed"));
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, { content_status: "draft" }),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    await act(async () => {
      result.current.importSourceDocument({
        title: "Retry Source",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# Retry\n",
      });
    });

    await waitFor(() => {
      expect(result.current.importError).toMatch(/prepare failed/i);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
    expect(result.current.pendingImportDocumentId).toBe(DOC_B);

    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...imported, content_status: "committed", revision: 2 },
      normalized_content_sha256: markdownDigest("# Retry\n"),
      writer_ok: true,
      diagnostics: [],
    });
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, { content_status: "committed", revision: 2 }, {
        markdown: "# Retry\n",
        file_exists: false,
      }),
    );

    await act(async () => {
      result.current.retryImportSource({ markdown: "# Retry\n" });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
  });

  it("post-commit import activation failure retries open without prepare or commit", async () => {
    const imported = buildRecord(DOC_B, {
      title: "Imported Source",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(imported);
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...imported, content_status: "committed", revision: 2 },
      normalized_content_sha256: markdownDigest("# Imported\n"),
      writer_ok: true,
      diagnostics: [],
    });

    const saved = mockSnapshot(DOC_B, {
      ...imported, content_status: "committed", revision: 2,
    }, { markdown: "# Imported\n" });
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(saved);
    let activationAttempts = 0;
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async id => {
      if (id === DOC_A) return mockSnapshot(DOC_A, { content_status: "committed" });
      activationAttempts += 1;
      if (activationAttempts === 1) throw new Error("activation failed");
      return saved;
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    await act(async () => {
      result.current.importSourceDocument({
        title: "Imported Source",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(result.current.activationError).toMatch(/Source imported; could not open it yet/i);
    });
    expect(result.current.activeRecord?.document_id).toBe(DOC_A);
    expect(result.current.pendingImportDocumentId).toBe(DOC_B);
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
    expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledTimes(1);

    expect(liveApi.getCommittedPageSnapshot).not.toHaveBeenCalled();
    vi.mocked(liveApi.admitNativeWorldSource).mockReturnValueOnce(new Promise(() => {}));
    await act(async () => {
      result.current.retryCreatedDocument();
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
    expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
    expect(result.current.activationError).toBeNull();
    expect(liveApi.getCommittedPageSnapshot).toHaveBeenCalledExactlyOnceWith(DOC_B);
    expect(result.current.initialEditorSnapshot).toBe(saved);
  });

  it("does not POST a second create when import is already in flight", async () => {
    let resolveCreate: ((value: WorkspaceDocumentRecord) => void) | null = null;
    const imported = buildRecord(DOC_B, {
      title: "Overlapping Import",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveCreate = resolve;
        }),
    );
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...imported, content_status: "committed", revision: 2 },
      normalized_content_sha256: markdownDigest("# First\n"),
      writer_ok: true,
      diagnostics: [],
    });
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, { content_status: "committed", revision: 2 }),
    );

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.importSourceDocument({
        title: "Overlapping Import",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# First\n",
      });
    });

    await act(async () => {
      result.current.importSourceDocument({
        title: "Overlapping Import",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# Second\n",
      });
    });

    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);

    await act(async () => {
      resolveCreate?.(imported);
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(result.current.creating).toBe(false);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
  });

  it("fresh Import creates a new identity even when an active draft exists", async () => {
    const blankSource = buildRecord(DOC_A, {
      title: "Blank Source",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      content_status: "draft",
    });
    const imported = buildRecord(DOC_B, {
      title: "Imported Source",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
    });
    vi.mocked(liveApi.createWorkspaceDocument)
      .mockResolvedValueOnce(blankSource)
      .mockResolvedValueOnce(imported);
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, {
        campaign_id: "longmont-c2",
        world_id: "eldyrwild",
        content_status: id === DOC_A ? "draft" : "committed",
        revision: id === DOC_A ? 1 : 2,
        title: id === DOC_A ? "Blank Source" : "Imported Source",
      }),
    );
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...imported, content_status: "committed", revision: 2 },
      normalized_content_sha256: markdownDigest("# Imported\n"),
      writer_ok: true,
      diagnostics: [],
    });

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.createDocument({
        title: "Blank Source",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
      });
    });
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);

    await act(async () => {
      result.current.importSourceDocument({
        title: "Imported Source",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(2);
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ document_id: DOC_B }),
    );
    expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ document_id: DOC_B }),
    );
  });

  it("creates a new document when importing into a committed active source", async () => {
    const committedActive = buildRecord(DOC_A, {
      campaign_id: "longmont-c1",
      content_status: "committed",
      revision: 2,
    });
    const imported = buildRecord("33333333-3333-4333-8333-333333333333", {
      title: "Imported Source",
      campaign_id: "longmont-c1",
      world_id: "eldyrwild",
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValueOnce(imported);
    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({ campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
      schema_version: "dmb_workspace_document_registry_v1",
      records: [committedActive, buildRecord(DOC_B, { campaign_id: "longmont-c2" })],
    });
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, {
        campaign_id: id === DOC_A ? "longmont-c1" : "longmont-c2",
        content_status: id === imported.document_id ? "committed" : "committed",
        revision: 2,
      }),
    );
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: imported.document_id,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: imported.document_id,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...imported, content_status: "committed", revision: 2 },
      normalized_content_sha256: markdownDigest("# Imported\n"),
      writer_ok: true,
      diagnostics: [],
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    await act(async () => {
      result.current.importSourceDocument({
        title: "Imported Source",
        destination: { kind: "campaign", campaignId: "longmont-c1" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(imported.document_id);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ document_id: imported.document_id }),
    );
  });

  it("fails ambiguous commit reconcile when snapshot markdown differs", async () => {
    const imported = buildRecord(DOC_B, {
      title: "Ambiguous Import",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(imported);
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockRejectedValue(new Error("network lost"));
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(
        id,
        {
          campaign_id: "longmont-c2",
          world_id: "eldyrwild",
          content_status: id === DOC_B ? "committed" : "committed",
          revision: id === DOC_B ? 2 : 2,
        },
        {
          markdown: id === DOC_B ? "# Different content\n" : "",
          file_exists: id === DOC_B,
        },
      ),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    await act(async () => {
      result.current.importSourceDocument({
        title: "Ambiguous Import",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(result.current.importError).toMatch(/does not match pasted Markdown/i);
    });
    expect(result.current.activeRecord?.document_id).toBe(DOC_A);
    expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
  });

  it("reconciles ambiguous commit via snapshot without a second commit", async () => {
    const imported = buildRecord(DOC_B, {
      title: "Ambiguous Import",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(imported);
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockRejectedValue(new Error("network lost"));
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(
        id,
        {
          campaign_id: "longmont-c2",
          world_id: "eldyrwild",
          content_status: "committed",
          revision: 2,
        },
        {
          markdown: "# Imported\n",
          file_exists: false,
        },
      ),
    );
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async id =>
      mockSnapshot(id, id === DOC_A ? { content_status: "committed" } : {
        ...imported, content_status: "committed", revision: 2,
      }, { markdown: "# Imported\n" }),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));

    await act(async () => {
      result.current.importSourceDocument({
        title: "Ambiguous Import",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
    expect(liveApi.getCommittedPageSnapshot).toHaveBeenCalledExactlyOnceWith(DOC_B);
    expect(liveApi.admitNativeWorldSource).toHaveBeenCalledExactlyOnceWith(DOC_B, 2, "a".repeat(64));

    await act(async () => {
      result.current.retryImportSource({ markdown: "# Imported\n" });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
  });

  it("restores pending import from sessionStorage when URL still shows previous document", async () => {
    const blankSource = buildRecord(DOC_B, {
      title: "Imported Source",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      content_status: "draft",
    });
    sessionStorage.setItem(
      "dmb.build.pendingSourceImport.v1",
      JSON.stringify({ documentId: DOC_B }),
    );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, {
        campaign_id: id === DOC_B ? "longmont-c2" : "longmont-c1",
        world_id: "eldyrwild",
        title: id === DOC_B ? blankSource.title : "Previous Source",
        content_status: id === DOC_B ? "draft" : "committed",
        revision: id === DOC_B ? 1 : 2,
      }),
    );
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: blankSource.title,
      target_relpath: blankSource.target_relpath ?? "",
      target_display_path: blankSource.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: blankSource.title,
      target_relpath: blankSource.target_relpath ?? "",
      target_display_path: blankSource.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...blankSource, content_status: "committed", revision: 2 },
      normalized_content_sha256: markdownDigest("# Imported\n"),
      writer_ok: true,
      diagnostics: [],
    });
    const snapshot = mockSnapshot(DOC_B, {
      ...blankSource, content_status: "committed", revision: 2,
    }, { markdown: "# Imported\n" });
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async id =>
      id === DOC_B ? snapshot : mockSnapshot(id, { content_status: "committed" }),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result, unmount } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));
    expect(result.current.pendingImportDocumentId).toBe(DOC_B);

    unmount();

    const { result: reloaded } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(reloaded.current.activeRecord?.document_id).toBe(DOC_A));
    expect(reloaded.current.pendingImportDocumentId).toBe(DOC_B);

    await act(async () => {
      reloaded.current.importSourceDocument({
        title: "Imported Source",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(reloaded.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    expect(liveApi.getCommittedPageSnapshot).toHaveBeenCalledExactlyOnceWith(DOC_B);
    expect(reloaded.current.initialEditorSnapshot).toBe(snapshot);
  });

  it("does not reuse active empty draft when campaign mismatches import form", async () => {
    const blankC1 = buildRecord(DOC_A, {
      title: "Blank C1",
      campaign_id: "longmont-c1",
      world_id: "eldyrwild",
      content_status: "draft",
    });
    const imported = buildRecord(DOC_B, {
      title: "Imported C2",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(imported);
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, {
        campaign_id: id === DOC_A ? "longmont-c1" : "longmont-c2",
        world_id: "eldyrwild",
        content_status: id === DOC_A ? "draft" : "committed",
        revision: id === DOC_A ? 1 : 2,
      }),
    );
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...imported, content_status: "committed", revision: 2 },
      normalized_content_sha256: markdownDigest("# Imported\n"),
      writer_ok: true,
      diagnostics: [],
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));
    expect(result.current.activeRecord?.content_status).toBe("draft");

    await act(async () => {
      result.current.importSourceDocument({
        title: "Imported C2",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Imported C2",
        campaign_id: "longmont-c2",
      }),
    );
    void blankC1;
  });

  it("rejects committed pending recovery when campaign/world scope mismatches", async () => {
    const pendingCommitted = buildRecord(DOC_B, {
      title: "Pending C2",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      content_status: "committed",
      revision: 2,
    });
    sessionStorage.setItem(
      "dmb.build.pendingSourceImport.v1",
      JSON.stringify({ documentId: DOC_B }),
    );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(
        id,
        {
          campaign_id: id === DOC_B ? "longmont-c2" : "longmont-c1",
          world_id: "eldyrwild",
          content_status: "committed",
          revision: 2,
          title: id === DOC_B ? pendingCommitted.title : `Source ${id.slice(0, 4)}`,
        },
        {
          markdown: id === DOC_B ? "# Imported\n" : "",
          file_exists: id === DOC_B,
        },
      ),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));
    expect(result.current.pendingImportDocumentId).toBe(DOC_B);

    await act(async () => {
      result.current.importSourceDocument({
        title: "Imported C1",
        destination: { kind: "campaign", campaignId: "longmont-c1" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(result.current.importError).toMatch(/different destination/i);
    });
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    expect(liveApi.commitTiptapMarkdownWrite).not.toHaveBeenCalled();
    expect(result.current.activeRecord?.document_id).toBe(DOC_A);
    expect(result.current.pendingImportDocumentId).toBe(DOC_B);
  });

  it("updates title on pending reuse before source_import when form title differs", async () => {
    const blankSource = buildRecord(DOC_B, {
      title: "Blank Source",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      content_status: "draft",
    });
    const retitled = { ...blankSource, title: "Imported Source", revision: 2 };
    sessionStorage.setItem(
      "dmb.build.pendingSourceImport.v1",
      JSON.stringify({ documentId: DOC_B }),
    );
    vi.mocked(liveApi.updateWorkspaceDocumentMetadata).mockResolvedValue(retitled);
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, {
        campaign_id: id === DOC_B ? "longmont-c2" : "longmont-c1",
        world_id: "eldyrwild",
        content_status: id === DOC_B ? "draft" : "committed",
        revision: id === DOC_B ? 1 : 2,
        title: id === DOC_B ? "Blank Source" : `Source ${id.slice(0, 4)}`,
      }),
    );
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: retitled.title,
      target_relpath: retitled.target_relpath ?? "",
      target_display_path: retitled.target_relpath ?? "",
      registry_revision: 2,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: retitled.title,
      target_relpath: retitled.target_relpath ?? "",
      target_display_path: retitled.target_relpath ?? "",
      registry_revision: 3,
      committed_revision: 3,
      committed_record: { ...retitled, content_status: "committed", revision: 3 },
      normalized_content_sha256: markdownDigest("# Imported\n"),
      writer_ok: true,
      diagnostics: [],
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));
    expect(result.current.pendingImportDocumentId).toBe(DOC_B);

    await act(async () => {
      result.current.importSourceDocument({
        title: "Imported Source",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(result.current.activeRecord?.document_id).toBe(DOC_B);
    });
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    expect(liveApi.updateWorkspaceDocumentMetadata).toHaveBeenCalledWith(DOC_B, {
      title: "Imported Source",
      expected_revision: 1,
    });
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({
        document_id: DOC_B,
        expected_revision: 2,
      }),
    );
  });

  it("rejects whitespace-only markdown in importSourceDocument", async () => {
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.importSourceDocument({
        title: "Whitespace",
        destination: { kind: "campaign", campaignId: "longmont-c2" },
        markdown: "   \n\t  \n",
      });
    });

    expect(result.current.importError).toMatch(/Paste non-empty Markdown/i);
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
  });

  it("new world create calls createWorldContainer once then posts document with matching world ids", async () => {
    vi.mocked(liveApi.createWorldContainer).mockResolvedValue(GLASS_ORCHARD_WORLD);
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(
      buildRecord(DOC_B, {
        title: "Orchard Lore",
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
      }),
    );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, {
        title: "Orchard Lore",
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
      }),
    );

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.createDocument({
        title: "Orchard Lore",
        destination: { kind: "new_world", name: "The Glass Orchard" },
      });
    });

    await waitForWorldDocumentUrl(GLASS_ORCHARD_WORLD.world_id, DOC_B);
    expect(result.current.activeRecord).toBeNull();
    expect(liveApi.createWorldContainer).toHaveBeenCalledTimes(1);
    expect(liveApi.createWorldContainer).toHaveBeenCalledWith({ name: "The Glass Orchard" });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Orchard Lore",
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
        kind: "worldbuilding_source",
      }),
    );
    expect(liveApi.listWorldContainers).toHaveBeenCalledTimes(2);
  });

  it("new world import calls createWorldContainer then source_import with exact world ids", async () => {
    const imported = buildRecord(DOC_B, {
      title: "Imported Orchard",
      campaign_id: GLASS_ORCHARD_WORLD.world_id,
      world_id: GLASS_ORCHARD_WORLD.world_id,
      target_relpath: `corpus/the-glass-orchard-markdown/_dungeonbuddy/sources/${DOC_B}/source.md`,
    });
    vi.mocked(liveApi.createWorldContainer).mockResolvedValue(GLASS_ORCHARD_WORLD);
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(imported);
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...imported, content_status: "committed", revision: 2 },
      normalized_content_sha256: markdownDigest("# Orchard\n"),
      writer_ok: true,
      diagnostics: [],
    });
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, {
        title: "Imported Orchard",
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
        content_status: "committed",
        revision: 2,
      }),
    );

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.importSourceDocument({
        title: "Imported Orchard",
        destination: { kind: "new_world", name: "The Glass Orchard" },
        markdown: "# Orchard\n",
      });
    });

    await waitForWorldDocumentUrl(GLASS_ORCHARD_WORLD.world_id, DOC_B);
    expect(result.current.activeRecord).toBeNull();
    expect(liveApi.createWorldContainer).toHaveBeenCalledTimes(1);
    expect(liveApi.createWorldContainer).toHaveBeenCalledWith({ name: "The Glass Orchard" });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Imported Orchard",
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
      }),
    );
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({
        document_id: DOC_B,
        write_mode: "source_import",
      }),
    );
    expect(liveApi.listWorldContainers).toHaveBeenCalledTimes(2);
  });

  it("imports to an alternate existing World without resolving its source through the old Build scope", async () => {
    const imported = buildRecord(DOC_B, {
      title: "Alternate Import",
      campaign_id: GLASS_ORCHARD_WORLD.world_id,
      world_id: GLASS_ORCHARD_WORLD.world_id,
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(imported);
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_confirm_token: "confirm-token",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: imported.title,
      target_relpath: imported.target_relpath ?? "",
      target_display_path: imported.target_relpath ?? "",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: { ...imported, content_status: "committed", revision: 2 },
      normalized_content_sha256: markdownDigest("# Alternate Import\n"),
      writer_ok: true,
      diagnostics: [],
    });
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(
      mockSnapshot(DOC_B, {
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
        content_status: "committed",
        revision: 2,
      }, {
        markdown: "# Alternate Import\n",
        file_exists: false,
      }),
    );
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.importSourceDocument({
        title: imported.title,
        destination: { kind: "world", worldId: GLASS_ORCHARD_WORLD.world_id },
        markdown: "# Alternate Import\n",
      });
    });

    await waitForWorldDocumentUrl(GLASS_ORCHARD_WORLD.world_id, DOC_B);
    expect(result.current.activeRecord).toBeNull();
    expect(result.current.pendingImportDocumentId).toBeNull();
    expect(result.current.importError).toBeNull();
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledWith(expect.objectContaining({
      campaign_id: GLASS_ORCHARD_WORLD.world_id,
      world_id: GLASS_ORCHARD_WORLD.world_id,
    }));
    expect(liveApi.getCommittedPageSnapshot).not.toHaveBeenCalled();
    expect(liveApi.admitNativeWorldSource).toHaveBeenCalledWith(
      DOC_B,
      2,
      markdownDigest("# Alternate Import\n"),
    );
    expect(liveApi.createWorldContainer).not.toHaveBeenCalled();
    expect(liveApi.listWorldContainers).toHaveBeenCalledTimes(1);
  });

  it("retries source create after new world was created without minting a second distinct world", async () => {
    vi.mocked(liveApi.createWorldContainer).mockResolvedValue(GLASS_ORCHARD_WORLD);
    vi.mocked(liveApi.createWorkspaceDocument)
      .mockRejectedValueOnce(new Error("create failed"))
      .mockResolvedValueOnce(
        buildRecord(DOC_B, {
          title: "Retry Lore",
          campaign_id: GLASS_ORCHARD_WORLD.world_id,
          world_id: GLASS_ORCHARD_WORLD.world_id,
        }),
      );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, {
        title: "Retry Lore",
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
      }),
    );

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.createDocument({
        title: "Retry Lore",
        destination: { kind: "new_world", name: "The Glass Orchard" },
      });
    });

    await waitFor(() => {
      expect(result.current.createError).toMatch(/world was created/i);
    });
    expect(liveApi.createWorldContainer).toHaveBeenCalledTimes(1);

    await act(async () => {
      result.current.createDocument({
        title: "Retry Lore",
        destination: { kind: "new_world", name: "The Glass Orchard" },
      });
    });

    await waitForWorldDocumentUrl(GLASS_ORCHARD_WORLD.world_id, DOC_B);
    expect(result.current.activeRecord).toBeNull();
    expect(liveApi.createWorldContainer).toHaveBeenCalledTimes(2);
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(2);
    for (const [request] of vi.mocked(liveApi.createWorkspaceDocument).mock.calls) {
      expect(request.world_id).toBe(GLASS_ORCHARD_WORLD.world_id);
      expect(request.campaign_id).toBe(GLASS_ORCHARD_WORLD.world_id);
    }
  });

  it.each([400, 401, 403, 422])("does not retry a rejected World create (%i)", async (status) => {
    vi.mocked(liveApi.createWorldContainer).mockRejectedValue(
      new liveApi.LiveApiError("World creation rejected", status),
    );
    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.createDocument({
        title: "Orchard notes",
        destination: { kind: "new_world", name: "The Glass Orchard" },
      });
    });

    await waitFor(() => expect(result.current.createError).toMatch(/World creation rejected/));
    expect(liveApi.createWorldContainer).toHaveBeenCalledTimes(1);
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
  });

  it("reconciles ambiguous world create by retrying server idempotent POST", async () => {
    vi.mocked(liveApi.createWorldContainer)
      .mockRejectedValueOnce(new Error("network lost"))
      .mockResolvedValueOnce(GLASS_ORCHARD_WORLD);
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(
      buildRecord(DOC_B, {
        title: "Reconciled Orchard",
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
      }),
    );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(id, {
        title: "Reconciled Orchard",
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
      }),
    );

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.listStatus).toBe("ready"));

    await act(async () => {
      result.current.createDocument({
        title: "Reconciled Orchard",
        destination: { kind: "new_world", name: "The Glass Orchard" },
      });
    });

    await waitForWorldDocumentUrl(GLASS_ORCHARD_WORLD.world_id, DOC_B);
    expect(result.current.activeRecord).toBeNull();
    expect(liveApi.createWorldContainer).toHaveBeenCalledTimes(2);
    expect(liveApi.createWorldContainer).toHaveBeenNthCalledWith(1, {
      name: "The Glass Orchard",
    });
    expect(liveApi.createWorldContainer).toHaveBeenNthCalledWith(2, {
      name: "The Glass Orchard",
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledWith(
      expect.objectContaining({
        campaign_id: GLASS_ORCHARD_WORLD.world_id,
        world_id: GLASS_ORCHARD_WORLD.world_id,
      }),
    );
  });

  it("keeps kind-qualified managed world destination when world_id collides with a campaign id", async () => {
    const collidingWorld = {
      schema_version: "dmb_world_container_record_v1" as const,
      world_id: "longmont-c2",
      name: "Longmont C2",
      source_root_relpath: "corpus/longmont-c2-markdown",
      created_at: "2026-07-22T00:00:00Z",
    };
    vi.mocked(liveApi.listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [collidingWorld],
    });
    vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(
      mockSnapshot(DOC_B, {
        campaign_id: "longmont-c2",
        world_id: "longmont-c2",
        title: "Colliding World Source",
      }),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_B}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_B));

    const campaignOption = result.current.destinationOptions.find(
      (option) => option.value === "campaign:longmont-c2",
    );
    const worldOption = result.current.destinationOptions.find(
      (option) => option.value === "world:longmont-c2",
    );
    expect(campaignOption).toEqual(
      expect.objectContaining({
        kind: "campaign",
        campaignId: "longmont-c2",
        worldId: "eldyrwild",
      }),
    );
    expect(worldOption).toEqual(
      expect.objectContaining({
        kind: "world",
        worldId: "longmont-c2",
        label: "Longmont C2",
      }),
    );
    expect(result.current.suggestedDestinationValue).toBe("world:longmont-c2");
  });

  it("fails closed when pending import destination world differs from form destination", async () => {
    const pendingCommitted = buildRecord(DOC_B, {
      title: "Pending World",
      campaign_id: GLASS_ORCHARD_WORLD.world_id,
      world_id: GLASS_ORCHARD_WORLD.world_id,
      content_status: "committed",
      revision: 2,
    });
    sessionStorage.setItem(
      "dmb.build.pendingSourceImport.v1",
      JSON.stringify({ documentId: DOC_B }),
    );
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async (id) =>
      mockSnapshot(
        id,
        {
          campaign_id: id === DOC_B ? GLASS_ORCHARD_WORLD.world_id : "longmont-c1",
          world_id: id === DOC_B ? GLASS_ORCHARD_WORLD.world_id : "eldyrwild",
          content_status: "committed",
          revision: 2,
          title: id === DOC_B ? pendingCommitted.title : `Source ${id.slice(0, 4)}`,
        },
        {
          markdown: id === DOC_B ? "# Imported\n" : "",
          file_exists: id === DOC_B,
        },
      ),
    );
    window.history.pushState({}, "", `/build?documentId=${DOC_A}`);

    const { result } = renderHook(() => useBuildWorkspaceDocumentController());
    await waitFor(() => expect(result.current.activeRecord?.document_id).toBe(DOC_A));
    expect(result.current.pendingImportDocumentId).toBe(DOC_B);

    await act(async () => {
      result.current.importSourceDocument({
        title: "Different World Import",
        destination: { kind: "world", worldId: "eldyrwild" },
        markdown: "# Imported\n",
      });
    });

    await waitFor(() => {
      expect(result.current.importError).toMatch(/different destination/i);
    });
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    expect(liveApi.createWorldContainer).not.toHaveBeenCalled();
    expect(result.current.activeRecord?.document_id).toBe(DOC_A);
    expect(result.current.pendingImportDocumentId).toBe(DOC_B);
  });
  it.each(['guidance restart','new unsaved edits'])('cancels a staged source read after %s, retaining the old page and URL',async()=>{
    let release!:(value:ReturnType<typeof mockSnapshot>)=>void;
    const pending=new Promise<ReturnType<typeof mockSnapshot>>(resolve=>{release=resolve;});
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async id=>id===DOC_B?pending:mockSnapshot(id));
    window.history.replaceState({},'',`/build?documentId=${DOC_A}`);
    const {result}=renderHook(()=>useBuildWorkspaceDocumentController());
    await waitFor(()=>expect(result.current.activeDocumentId).toBe(DOC_A));
    let current=true,selection!:Promise<boolean>;
    act(()=>{selection=result.current.selectDocument(DOC_B,()=>current);});
    await waitFor(()=>expect(result.current.switching).toBe(true));
    current=false;
    await act(async()=>{release(mockSnapshot(DOC_B));await selection;});
    expect(result.current.activeDocumentId).toBe(DOC_A);expect(new URLSearchParams(window.location.search).get('documentId')).toBe(DOC_A);
    expect(result.current.switching).toBe(false);expect(result.current.switchError).toMatch(/canceled/);
    expect(liveApi.commitTiptapMarkdownWrite).not.toHaveBeenCalled();
  });
  it('does not clear a newer manual selection when a canceled guided read finishes',async()=>{
    const docC='33333333-3333-4333-8333-333333333333';
    let releaseB!:(value:ReturnType<typeof mockSnapshot>)=>void,releaseC!:(value:ReturnType<typeof mockSnapshot>)=>void;
    const b=new Promise<ReturnType<typeof mockSnapshot>>(resolve=>{releaseB=resolve;}),c=new Promise<ReturnType<typeof mockSnapshot>>(resolve=>{releaseC=resolve;});
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async id=>id===DOC_B?b:id===docC?c:mockSnapshot(id));
    window.history.replaceState({},'',`/build?documentId=${DOC_A}`);const {result}=renderHook(()=>useBuildWorkspaceDocumentController());
    await waitFor(()=>expect(result.current.activeDocumentId).toBe(DOC_A));let current=true,guided!:Promise<boolean>,manual!:Promise<boolean>;
    act(()=>{guided=result.current.selectDocument(DOC_B,()=>current);});
    await waitFor(()=>expect(result.current.switching).toBe(true));
    act(()=>{manual=result.current.selectDocument(docC);});current=false;
    await act(async()=>{releaseB(mockSnapshot(DOC_B));await guided;});
    expect(result.current.switching).toBe(true);expect(result.current.activeDocumentId).toBe(DOC_A);
    await act(async()=>{releaseC(mockSnapshot(docC));await manual;});expect(result.current.activeDocumentId).toBe(docC);
  });

  it.each(['revision','digest'])('refuses bound source %s drift before replacing the current editor or URL',async drift=>{
    const selected=vi.spyOn(worldSelection,'useSelectedWorld').mockReturnValue({kind:'managed',worldId:'world',name:'World',documentId:DOC_A});
    try{
      vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(async id=>{
        const snapshot=mockSnapshot(id,{world_id:'world',campaign_id:'world'});
        if(id===DOC_B){if(drift==='revision'){snapshot.loaded_revision=2;snapshot.record.revision=2;}else snapshot.content_sha256='b'.repeat(64);}return snapshot;
      });
      window.history.replaceState({},'',`/build?world=world&documentId=${DOC_A}`);const {result}=renderHook(()=>useBuildWorkspaceDocumentController());
      await waitFor(()=>expect(result.current.activeDocumentId).toBe(DOC_A));
      await act(async()=>{await result.current.selectDocument(DOC_B,()=>true,{worldId:'world',revision:1,digest:'a'.repeat(64)});});
      expect(result.current.activeDocumentId).toBe(DOC_A);expect(new URLSearchParams(window.location.search).get('documentId')).toBe(DOC_A);
      expect(result.current.switchError).toMatch(/bound saved source version is unavailable/);expect(liveApi.commitTiptapMarkdownWrite).not.toHaveBeenCalled();
    }finally{selected.mockRestore();}
  });

  it('refuses a newer source on guided routed entry without admitting it as the bound version',async()=>{
    const selected=vi.spyOn(worldSelection,'useSelectedWorld').mockReturnValue({kind:'managed',worldId:'world',name:'World',documentId:DOC_B});
    const admitted = vi.spyOn(worldSelection, "useAdmittedBuildSnapshot")
      .mockReturnValue(mockSnapshot(DOC_B, { world_id: "world", campaign_id: "world", revision: 1 }));
    try{
      vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(mockSnapshot(DOC_B,{world_id:'world',campaign_id:'world',revision:2}));
      window.history.replaceState({},'',`/build?world=world&documentId=${DOC_B}`);
      const scope:NavigationScope={worldId:'world',walkthroughId:'source-route',epoch:0,step:'source',index:0,bindings:{source:{kind:'source',worldId:'world',objectId:DOC_B,revision:1,digest:'a'.repeat(64)}}};
      const registry=new TourNavigationRegistry(()=>scope);registry.beginDestination(scope);
      const {result}=renderHook(()=>useBuildWorkspaceDocumentController(),{wrapper:({children})=>createElement(TourNavigationProvider,{registry,children})});
      await waitFor(()=>expect(result.current.loadStatus).toBe('error'));expect(result.current.activeRecord).toBeNull();expect(liveApi.commitTiptapMarkdownWrite).not.toHaveBeenCalled();
      expect(liveApi.getCommittedPageSnapshot).toHaveBeenCalledExactlyOnceWith(DOC_B);
      expect(liveApi.getWorkspaceDocumentSnapshot).not.toHaveBeenCalled();
    }finally{selected.mockRestore();admitted.mockRestore();}
  });

  it.each(['restart','step'])('does not admit a pending guided routed source after %s, allowing explicit ordinary selection',async kind=>{
    const selected=vi.spyOn(worldSelection,'useSelectedWorld').mockReturnValue({kind:'managed',worldId:'world',name:'World',documentId:DOC_B});
    try{
      let release!:(value:ReturnType<typeof mockSnapshot>)=>void;
      vi.mocked(liveApi.getCommittedPageSnapshot).mockReturnValueOnce(new Promise(resolve=>{release=resolve;}));
      window.history.replaceState({},'',`/build?world=world&documentId=${DOC_B}`);
      let scope:NavigationScope={worldId:'world',walkthroughId:'source-route',epoch:0,step:'source',index:0,bindings:{source:{kind:'source',worldId:'world',objectId:DOC_B,revision:1,digest:'a'.repeat(64)}}};
      const registry=new TourNavigationRegistry(()=>scope);registry.beginDestination(scope);
      const {result}=renderHook(()=>useBuildWorkspaceDocumentController(),{wrapper:({children})=>createElement(TourNavigationProvider,{registry,children})});
      await waitFor(()=>expect(release).toBeTypeOf('function'));scope=kind==='restart'?{...scope,walkthroughId:'replacement'}:{...scope,step:'authoring',index:1};
      await act(async()=>release(mockSnapshot(DOC_B,{world_id:'world',campaign_id:'world'})));
      expect(result.current.activeRecord).toBeNull();expect(result.current.switchError).toMatch(/canceled/);
      vi.mocked(liveApi.getCommittedPageSnapshot).mockResolvedValue(mockSnapshot(DOC_B,{world_id:'world',campaign_id:'world'}));
      await act(async()=>{await result.current.selectDocument(DOC_B);});expect(result.current.activeDocumentId).toBe(DOC_B);
      expect(liveApi.commitTiptapMarkdownWrite).not.toHaveBeenCalled();
    }finally{selected.mockRestore();}
  });

});
