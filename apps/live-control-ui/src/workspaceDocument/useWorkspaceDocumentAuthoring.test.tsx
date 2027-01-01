import * as markdownImport from "../tiptap/markdown/markdownToTiptap";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { Editor } from "@tiptap/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  commitTiptapMarkdownWrite,
  getWorkspaceDocumentSnapshot,
  prepareTiptapMarkdownWrite,
  saveAuthoredPage,
} from "../api/liveApi";
import type { WorkspaceDocumentSnapshot } from "../api/types";
import {
  FIXTURE_DOC_ID,
  fixtureWorkspaceDocumentRecord,
} from "../planSurface/config/planSessionDescriptor";
import {
  buildInitialWorkspaceDocumentLocalState,
  workspaceDocumentStorageKey,
  writeWorkspaceDocumentLocalState,
} from "../tiptap/state/tiptapLocalState";
import { useWorkspaceDocumentAuthoring } from "./useWorkspaceDocumentAuthoring";

vi.mock("../api/liveApi", () => ({
  getWorkspaceDocumentSnapshot: vi.fn(),
  prepareTiptapMarkdownWrite: vi.fn(),
  commitTiptapMarkdownWrite: vi.fn(),
  saveAuthoredPage: vi.fn(),
}));

const BUILD_DOC_ID = "11111111-1111-4111-8111-111111111111";

function buildSnapshot(overrides: Partial<WorkspaceDocumentSnapshot> = {}): WorkspaceDocumentSnapshot {
  const record = fixtureWorkspaceDocumentRecord({
    document_id: BUILD_DOC_ID,
    kind: "worldbuilding_source",
    campaign_id: "eldyrwild",
    target_session: null,
    revision: 1,
    content_status: "draft",
  });
  return {
    schema_version: "dmb_workspace_document_snapshot_v1",
    record,
    markdown: "# Build Source\n",
    content_sha256: "sha-build",
    file_fingerprint: "absent",
    file_exists: false,
    loaded_revision: 1,
    ...overrides,
  };
}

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

describe("useWorkspaceDocumentAuthoring", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    vi.mocked(getWorkspaceDocumentSnapshot).mockReset();
    vi.mocked(prepareTiptapMarkdownWrite).mockReset();
    vi.mocked(commitTiptapMarkdownWrite).mockReset();
    vi.mocked(saveAuthoredPage).mockReset();
    vi.mocked(getWorkspaceDocumentSnapshot).mockResolvedValue(buildSnapshot());
    vi.mocked(prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: BUILD_DOC_ID,
      title: "Build Source",
      target_relpath: "out/workspace/worldbuilding/build.md",
      target_display_path: "out/workspace/worldbuilding/build.md",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_phase: "prepare",
      writer_confirm_token: "confirm-token",
      writer_diff: "+# Build Source\n",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: BUILD_DOC_ID,
      title: "Build Source",
      target_relpath: "out/workspace/worldbuilding/build.md",
      target_display_path: "out/workspace/worldbuilding/build.md",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: fixtureWorkspaceDocumentRecord({
        document_id: BUILD_DOC_ID,
        kind: "worldbuilding_source",
        revision: 2,
        content_status: "committed",
      }),
      normalized_content_sha256: "sha-committed",
      writer_ok: true,
      bytes_written: 42,
      file_fingerprint: "fp-committed",
      diagnostics: [],
    });
  });

  it("reuses saved source diagnostics until the Markdown changes", async () => {
    const source = "A mill by the river.\n\n".repeat(3);
    const unsafe = "```json\n{}\n```\n";
    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot({ markdown: source }))
      .mockResolvedValueOnce(buildSnapshot({ markdown: unsafe }));
    const editor = createEditor("Mill");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID, surface: "build", kind: "worldbuilding_source",
    }));
    await waitFor(() => expect(result.current.phase).toBe("ready_clean"));
    act(() => result.current.setEditor(editor));
    const update = () => act(() => result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false }));
    const check = vi.spyOn(markdownImport, "hasBlockingMarkdownImportDiagnostics");
    try {
      for (let i = 0; i < 12; i++) {
        editor.editTo("Mill " + i);
        update();
      }
      expect(check.mock.calls.filter(([value]) => value === source).length).toBeLessThanOrEqual(1);
    } finally {
      check.mockRestore();
    }
    await act(async () => { await result.current.reloadFromSnapshot(); });
    act(() => result.current.setEditor(editor));
    update();
    await waitFor(() => expect(result.current.saveDisabledReason).toMatch(/preserved source/i));
    expect(JSON.parse(localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID))!).exported_markdown).toBe(unsafe);
  });

  it("preserves the live editor document key on an ordinary verified save", async () => {
    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot())
      .mockResolvedValueOnce(verificationSnapshotForRevision(2, "sha-committed", "fp-committed"));
    const editor = createEditor("The saved paragraph");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID, surface: "build", kind: "worldbuilding_source",
    }));
    await waitFor(() => expect(result.current.phase).toBe("ready_clean"));
    act(() => { result.current.setEditor(editor); result.current.markDirty(); });
    const key = result.current.documentKey;
    await act(async () => { await result.current.saveMarkdown(); });
    expect(result.current.phase).toBe("ready_clean");
    expect(result.current.snapshot?.loaded_revision).toBe(2);
    expect(result.current.documentKey).toBe(key);
    expect(result.current.editor).toBe(editor);
  });

  it("rejects wrong document kind without exposing record or writing local storage", async () => {
    vi.mocked(getWorkspaceDocumentSnapshot).mockResolvedValue(buildSnapshot({
      record: fixtureWorkspaceDocumentRecord({
        document_id: BUILD_DOC_ID,
        kind: "plan",
        target_session: 4,
      }),
      loaded_revision: 2,
    }));

    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("load_error");
    });
    expect(result.current.record).toBeNull();
    expect(result.current.snapshot).toBeNull();
    expect(window.localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID))).toBeNull();
  });

  it("shows the server's actual prepare rejection while preserving the draft", async () => {
    vi.mocked(prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: 'dmb_tiptap_markdown_write_prepare_v1', document_id: BUILD_DOC_ID,
      title: 'Build Source', target_relpath: 'out/workspace/worldbuilding/build.md',
      target_display_path: 'out/workspace/worldbuilding/build.md', registry_revision: 1,
      file_exists: false, writer_ok: false, writer_confirm_token: null,
      warnings: ['The table needs review.'], diagnostics: ['line 4: unsupported markup'],
    });
    const editor = createEditor('My unsaved page');
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({ documentId: BUILD_DOC_ID, surface: 'build', kind: 'worldbuilding_source' }));
    await waitFor(() => expect(result.current.phase).toBe('ready_clean'));
    act(() => { result.current.setEditor(editor); result.current.markDirty(); });
    await act(async () => { await result.current.saveMarkdown(); });
    expect(result.current.error).toContain('The table needs review.');
    expect(result.current.error).toContain('line 4: unsupported markup');
    expect(commitTiptapMarkdownWrite).not.toHaveBeenCalled();
    expect(JSON.stringify(editor.getJSON())).toContain('My unsaved page');
  });

  it("enters conflict when verification snapshot is N+1 while receipt is N", async () => {
    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot())
      .mockResolvedValueOnce(buildSnapshot({
        loaded_revision: 3,
        content_sha256: "sha-remote",
        record: fixtureWorkspaceDocumentRecord({
          document_id: BUILD_DOC_ID,
          kind: "worldbuilding_source",
          revision: 3,
          content_status: "committed",
        }),
      }));

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });

    act(() => {
      result.current.setEditor(editor);
    });
    act(() => {
      result.current.markDirty();
    });

    await act(async () => {
      await result.current.saveMarkdown();
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("conflict");
    });
    expect(result.current.saveDisabled).toBe(true);
    expect(result.current.snapshot?.loaded_revision).toBe(2);
  });

  it("preserves dirty when user edits during exact verification match", async () => {
    let releaseVerification: ((snapshot: WorkspaceDocumentSnapshot) => void) | undefined;
    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot())
      .mockImplementationOnce(() => new Promise((resolve) => {
        releaseVerification = resolve;
      }));

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });

    act(() => {
      result.current.setEditor(editor);
    });
    act(() => {
      result.current.markDirty();
    });

    let savePromise: Promise<void> | undefined;
    act(() => {
      savePromise = result.current.saveMarkdown();
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("committed_verification_pending");
    });

    act(() => {
      editor.editTo("Build Source during verify");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });

    await act(async () => {
      releaseVerification?.(buildSnapshot({
        loaded_revision: 2,
        content_sha256: "sha-committed",
        file_fingerprint: "fp-committed",
        markdown: "Build Source\n",
        record: fixtureWorkspaceDocumentRecord({
          document_id: BUILD_DOC_ID,
          kind: "worldbuilding_source",
          revision: 2,
          content_status: "committed",
        }),
      }));
      await savePromise;
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_dirty");
    });
    expect(result.current.dirty).toBe(true);
  });

  it("persists first user editor update and ignores programmatic hydration", async () => {
    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });

    act(() => {
      result.current.setEditor(editor);
    });

    act(() => {
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: true });
    });
    expect(result.current.dirty).toBe(false);

    act(() => {
      editor.editTo("Build Source edited");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });

    await waitFor(() => {
      expect(result.current.dirty).toBe(true);
    });
    const stored = window.localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID));
    expect(stored).toContain("Build Source edited");
  });

  function commitReceiptForRevision(revision: number, contentSha: string, fingerprint: string) {
    return {
      schema_version: "dmb_tiptap_markdown_write_commit_v1" as const,
      document_id: BUILD_DOC_ID,
      title: "Build Source",
      target_relpath: "out/workspace/worldbuilding/build.md",
      target_display_path: "out/workspace/worldbuilding/build.md",
      registry_revision: revision,
      committed_revision: revision,
      committed_record: fixtureWorkspaceDocumentRecord({
        document_id: BUILD_DOC_ID,
        kind: "worldbuilding_source",
        revision,
        content_status: "committed",
      }),
      normalized_content_sha256: contentSha,
      writer_ok: true,
      bytes_written: 42,
      file_fingerprint: fingerprint,
      diagnostics: [],
    };
  }

  function verificationSnapshotForRevision(revision: number, contentSha: string, fingerprint: string) {
    return buildSnapshot({
      loaded_revision: revision,
      content_sha256: contentSha,
      file_fingerprint: fingerprint,
      file_exists: true,
      record: fixtureWorkspaceDocumentRecord({
        document_id: BUILD_DOC_ID,
        kind: "worldbuilding_source",
        revision,
        content_status: "committed",
      }),
    });
  }

  it("records newly authoritative Markdown on a clean reopen for recovery", async () => {
    const key = workspaceDocumentStorageKey(BUILD_DOC_ID);
    const markdown = "```json\n{}\n```\n";
    const readSnapshot = vi.fn().mockResolvedValue(buildSnapshot({markdown}));
    const open = () => renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID, surface: "build", kind: "worldbuilding_source", readSnapshot,
    }));
    const first = open();
    await waitFor(() => expect(first.result.current.phase).toBe("ready_clean"));
    const saved = JSON.parse(localStorage.getItem(key)!);
    expect(saved.exported_markdown_authoritative).toBe(true);
    first.unmount();
    localStorage.setItem(key, JSON.stringify({...saved, exported_markdown_authoritative: false}));
    const peer = open();
    await waitFor(() => expect(peer.result.current.phase).toBe("ready_clean"));
    expect(JSON.parse(localStorage.getItem(key)!)).toMatchObject({
      exported_markdown_authoritative: true, exported_markdown: markdown,
    });
  });

  it("allows conversation refresh after local save and clean peer open", async () => {
    const key = workspaceDocumentStorageKey(BUILD_DOC_ID);
    const snapshot = (revision: number, text: string) => {
      const digest = String(revision).repeat(64);
      const saved = verificationSnapshotForRevision(revision, digest, "fp-" + revision);
      return {...saved, record: {...saved.record, world_id: "world"}, markdown: text,
        committed_markdown: text, committed_content_sha256: digest};
    };
    const readSnapshot = vi.fn().mockResolvedValueOnce(snapshot(1, "One lamp."))
      .mockResolvedValue(snapshot(2, "Two lamps."));
    const receipt = commitReceiptForRevision(2, "2".repeat(64), "fp-2");
    vi.mocked(commitTiptapMarkdownWrite).mockResolvedValue({
      ...receipt, committed_record: {...receipt.committed_record, world_id: "world"},
    });
    const open = () => renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID, surface: "build", kind: "worldbuilding_source", readSnapshot,
    }));
    const first = open();
    await waitFor(() => expect(first.result.current.phase).toBe("ready_clean"));
    act(() => first.result.current.setEditor(createEditor("Two lamps.")));
    act(() => first.result.current.markDirty());
    await act(async () => { await first.result.current.saveMarkdown(); });
    await waitFor(() => expect(first.result.current.phase).toBe("ready_clean"));
    const saved = localStorage.getItem(key)!;
    expect(JSON.parse(saved).base_revision).toBe(2);
    const peer = open();
    await waitFor(() => expect(peer.result.current.phase).toBe("ready_clean"));
    expect(localStorage.getItem(key)).toBe(saved);
    readSnapshot.mockResolvedValue(snapshot(3, "Four lamps."));
    await act(async () => { await first.result.current.refreshSavedPassage("world", () => true); });
    expect(first.result.current.snapshot?.markdown).toBe("Four lamps.");
  });

  async function runOverlappingSaveVerificationProof(resolveOrder: "AB" | "BA") {
    type PendingVerification = {
      resolve: (snapshot: WorkspaceDocumentSnapshot) => void;
    };
    const pendingVerifications: PendingVerification[] = [];

    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot())
      .mockImplementation(() => new Promise((resolve) => {
        pendingVerifications.push({ resolve });
      }));

    vi.mocked(commitTiptapMarkdownWrite)
      .mockResolvedValueOnce(commitReceiptForRevision(2, "sha-commit-2", "fp-2"))
      .mockResolvedValueOnce(commitReceiptForRevision(3, "sha-commit-3", "fp-3"));

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });

    act(() => {
      result.current.setEditor(editor);
    });

    act(() => {
      result.current.markDirty();
    });

    let saveA: Promise<void> | undefined;
    act(() => {
      saveA = result.current.saveMarkdown();
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("committed_verification_pending");
    });
    expect(pendingVerifications).toHaveLength(1);

    act(() => {
      editor.editTo("Build Source save B");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });

    let saveB: Promise<void> | undefined;
    act(() => {
      saveB = result.current.saveMarkdown();
    });

    await waitFor(() => {
      expect(pendingVerifications.length).toBeGreaterThanOrEqual(2);
    });

    const resolveA = () => {
      pendingVerifications[0]?.resolve(
        verificationSnapshotForRevision(2, "sha-commit-2", "fp-2"),
      );
    };
    const resolveB = () => {
      pendingVerifications[1]?.resolve(
        verificationSnapshotForRevision(3, "sha-commit-3", "fp-3"),
      );
    };

    await act(async () => {
      if (resolveOrder === "AB") {
        resolveA();
        await saveA;
        resolveB();
        await saveB;
      } else {
        resolveB();
        await saveB;
        resolveA();
        await saveA;
      }
    });

    await waitFor(() => {
      expect(result.current.phase).not.toBe("conflict");
    });
    expect(result.current.snapshot?.loaded_revision).toBe(3);

    vi.mocked(getWorkspaceDocumentSnapshot).mockReset();
    vi.mocked(getWorkspaceDocumentSnapshot).mockResolvedValue(
      verificationSnapshotForRevision(3, "sha-commit-3", "fp-3"),
    );
    vi.mocked(commitTiptapMarkdownWrite).mockResolvedValue(
      commitReceiptForRevision(4, "sha-commit-4", "fp-4"),
    );

    vi.mocked(prepareTiptapMarkdownWrite).mockClear();
    act(() => {
      result.current.markDirty();
    });
    await act(async () => {
      await result.current.saveMarkdown();
    });

    expect(prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ expected_revision: 3 }),
    );
  }

  it.each(["AB", "BA"] as const)(
    "ignores stale verification when overlapping saves resolve (%s)",
    async (resolveOrder) => {
      await runOverlappingSaveVerificationProof(resolveOrder);
    },
    10000,
  );

  it("quarantines stale snapshot when commit receipt omits file_fingerprint after writer_ok", async () => {
    const committedRecord = fixtureWorkspaceDocumentRecord({
      document_id: BUILD_DOC_ID,
      kind: "worldbuilding_source",
      revision: 2,
      content_status: "committed",
    });
    vi.mocked(commitTiptapMarkdownWrite).mockResolvedValueOnce({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: BUILD_DOC_ID,
      title: "Build Source",
      target_relpath: "out/workspace/worldbuilding/build.md",
      target_display_path: "out/workspace/worldbuilding/build.md",
      registry_revision: 2,
      committed_revision: 2,
      committed_record: committedRecord,
      normalized_content_sha256: "sha-committed",
      writer_ok: true,
      bytes_written: 42,
      file_fingerprint: null,
      diagnostics: [],
    });

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });

    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });

    await act(async () => {
      await result.current.saveMarkdown();
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("conflict");
    });
    expect(result.current.statusLabel).toMatch(/missing file_fingerprint/i);
    expect(result.current.snapshot).toBeNull();
    expect(result.current.record).toBeNull();
    expect(result.current.saveDisabled).toBe(true);
    expect(getWorkspaceDocumentSnapshot).toHaveBeenCalledTimes(1);

    const storedRaw = window.localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID));
    expect(storedRaw).toBeTruthy();
    const stored = JSON.parse(storedRaw!);
    expect(stored.base_revision).toBe(2);
    expect(stored.base_content_sha256).toBe("sha-committed");

    vi.mocked(getWorkspaceDocumentSnapshot).mockResolvedValue(
      verificationSnapshotForRevision(2, "sha-committed", "fp-server-2"),
    );
    await act(async () => {
      await result.current.reloadFromSnapshot();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    expect(result.current.snapshot?.loaded_revision).toBe(2);
    expect(result.current.record?.revision).toBe(2);
  });

  it("ignores verification A while Save B commit is still pending", async () => {
    type PendingVerification = { resolve: (snapshot: WorkspaceDocumentSnapshot) => void };
    const pendingVerifications: PendingVerification[] = [];
    let releaseCommitB: ((receipt: ReturnType<typeof commitReceiptForRevision>) => void) | undefined;

    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot())
      .mockImplementation(() => new Promise((resolve) => {
        pendingVerifications.push({ resolve });
      }));
    vi.mocked(commitTiptapMarkdownWrite)
      .mockResolvedValueOnce(commitReceiptForRevision(2, "sha-commit-2", "fp-2"))
      .mockImplementationOnce(() => new Promise((resolve) => {
        releaseCommitB = resolve;
      }));

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });

    let saveA: Promise<void> | undefined;
    act(() => {
      saveA = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("committed_verification_pending");
    });
    expect(pendingVerifications).toHaveLength(1);

    act(() => {
      editor.editTo("Build Source save B content");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });
    await waitFor(() => {
      expect(result.current.dirty).toBe(true);
      expect(result.current.phase).toBe("ready_dirty");
    });

    let saveB: Promise<void> | undefined;
    act(() => {
      saveB = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("committing");
    });
    expect(result.current.saveDisabled).toBe(true);

    await act(async () => {
      pendingVerifications[0]?.resolve(
        verificationSnapshotForRevision(2, "sha-commit-2", "fp-2"),
      );
      await saveA;
    });

    expect(result.current.phase).toBe("committing");
    expect(result.current.saveDisabled).toBe(true);
    expect(result.current.dirty).toBe(true);
    const storedDuringB = window.localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID));
    expect(storedDuringB).toContain("Build Source save B content");

    await act(async () => {
      releaseCommitB?.(commitReceiptForRevision(3, "sha-commit-3", "fp-3"));
      await waitFor(() => {
        expect(pendingVerifications.length).toBeGreaterThanOrEqual(2);
      });
      pendingVerifications[1]?.resolve(
        verificationSnapshotForRevision(3, "sha-commit-3", "fp-3"),
      );
      await saveB;
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    expect(result.current.snapshot?.loaded_revision).toBe(3);
  });

  it("keeps Save B prepare failure authoritative when verification A resolves afterward", async () => {
    type PendingVerification = { resolve: (snapshot: WorkspaceDocumentSnapshot) => void };
    const pendingVerifications: PendingVerification[] = [];
    let releasePrepareB: ((error: Error) => void) | undefined;

    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot())
      .mockImplementation(() => new Promise((resolve) => {
        pendingVerifications.push({ resolve });
      }));
    vi.mocked(commitTiptapMarkdownWrite)
      .mockResolvedValueOnce(commitReceiptForRevision(2, "sha-commit-2", "fp-2"));
    vi.mocked(prepareTiptapMarkdownWrite)
      .mockResolvedValueOnce({
        schema_version: "dmb_tiptap_markdown_write_prepare_v1",
        document_id: BUILD_DOC_ID,
        title: "Build Source",
        target_relpath: "out/workspace/worldbuilding/build.md",
        target_display_path: "out/workspace/worldbuilding/build.md",
        registry_revision: 1,
        file_exists: false,
        writer_ok: true,
        writer_phase: "prepare",
        writer_confirm_token: "confirm-token",
        writer_diff: "+# Build Source\n",
        warnings: [],
        diagnostics: [],
      })
      .mockImplementationOnce(() => new Promise((_resolve, reject) => {
        releasePrepareB = reject;
      }));

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });

    let saveA: Promise<void> | undefined;
    act(() => {
      saveA = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("committed_verification_pending");
    });

    act(() => {
      editor.editTo("Build Source after A");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });

    let saveB: Promise<void> | undefined;
    act(() => {
      saveB = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("preparing");
    });

    await act(async () => {
      releasePrepareB?.(new Error("prepare B failed"));
      await saveB;
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("save_error");
    });
    expect(result.current.error).toMatch(/prepare B failed/);

    await act(async () => {
      pendingVerifications[0]?.resolve(
        verificationSnapshotForRevision(2, "sha-commit-2", "fp-2"),
      );
      await saveA;
    });

    expect(result.current.phase).toBe("save_error");
    expect(result.current.error).toMatch(/prepare B failed/);
    expect(result.current.phase).not.toBe("ready_clean");

    vi.mocked(prepareTiptapMarkdownWrite).mockClear();
    vi.mocked(prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: BUILD_DOC_ID,
      title: "Build Source",
      target_relpath: "out/workspace/worldbuilding/build.md",
      target_display_path: "out/workspace/worldbuilding/build.md",
      registry_revision: 2,
      file_exists: true,
      writer_ok: true,
      writer_phase: "prepare",
      writer_confirm_token: "confirm-token-retry",
      writer_diff: "+retry\n",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(getWorkspaceDocumentSnapshot).mockResolvedValue(
      verificationSnapshotForRevision(2, "sha-commit-2", "fp-2"),
    );
    vi.mocked(commitTiptapMarkdownWrite).mockResolvedValue(
      commitReceiptForRevision(3, "sha-commit-3", "fp-3"),
    );

    act(() => {
      result.current.markDirty();
    });
    await act(async () => {
      await result.current.saveMarkdown();
    });
    expect(prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ expected_revision: 2 }),
    );
  });

  it("keeps Save B commit failure authoritative when verification A resolves afterward", async () => {
    type PendingVerification = { resolve: (snapshot: WorkspaceDocumentSnapshot) => void };
    const pendingVerifications: PendingVerification[] = [];
    let releaseCommitB: ((error: Error) => void) | undefined;

    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot())
      .mockImplementation(() => new Promise((resolve) => {
        pendingVerifications.push({ resolve });
      }));
    vi.mocked(commitTiptapMarkdownWrite)
      .mockResolvedValueOnce(commitReceiptForRevision(2, "sha-commit-2", "fp-2"))
      .mockImplementationOnce(() => new Promise((_resolve, reject) => {
        releaseCommitB = reject;
      }));

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });

    let saveA: Promise<void> | undefined;
    act(() => {
      saveA = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("committed_verification_pending");
    });

    act(() => {
      editor.editTo("Build Source after A for commit fail");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });

    let saveB: Promise<void> | undefined;
    act(() => {
      saveB = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("committing");
    });
    expect(result.current.saveDisabled).toBe(true);

    await act(async () => {
      releaseCommitB?.(new Error("commit B failed"));
      await saveB;
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("save_error");
    });
    expect(result.current.error).toMatch(/commit B failed/);

    await act(async () => {
      pendingVerifications[0]?.resolve(
        verificationSnapshotForRevision(2, "sha-commit-2", "fp-2"),
      );
      await saveA;
    });

    expect(result.current.phase).toBe("save_error");
    expect(result.current.error).toMatch(/commit B failed/);
    // B finished with save_error; save may be enabled again for retry, but A must not
    // have cleared B's error into ready_clean / accidentally opened a third save path.
    expect(result.current.phase).not.toBe("ready_clean");
    expect(result.current.phase).not.toBe("committed_verification_pending");
  });

  it("keeps dirty unsaved state and committed revision when verification throws after post-commit edits", async () => {
    let failVerification: (() => void) | undefined;
    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot())
      .mockImplementationOnce(() => new Promise((_resolve, reject) => {
        failVerification = () => reject(new Error("verification GET failed"));
      }));

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });

    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });

    let savePromise: Promise<void> | undefined;
    act(() => {
      savePromise = result.current.saveMarkdown();
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("committed_verification_pending");
    });

    act(() => {
      editor.editTo("Edited during verification");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });

    await act(async () => {
      failVerification?.();
      await savePromise;
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_dirty");
    });
    expect(result.current.dirty).toBe(true);
    expect(result.current.statusLabel).toMatch(/Unsaved local changes/);

    vi.mocked(prepareTiptapMarkdownWrite).mockClear();
    act(() => {
      result.current.markDirty();
    });
    await act(async () => {
      await result.current.saveMarkdown();
    });

    expect(prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ expected_revision: 2 }),
    );
  });

  it("ignores a superseded open when a later reload completes first", async () => {
    const DOC_B = "22222222-2222-4222-8222-222222222222";
    let releaseA: ((snapshot: WorkspaceDocumentSnapshot) => void) | undefined;
    let releaseB: ((snapshot: WorkspaceDocumentSnapshot) => void) | undefined;

    vi.mocked(getWorkspaceDocumentSnapshot).mockImplementation((documentId: string) => {
      if (documentId === BUILD_DOC_ID) {
        return new Promise((resolve) => {
          releaseA = resolve;
        });
      }
      return new Promise((resolve) => {
        releaseB = resolve;
      });
    });

    const { result, rerender } = renderHook(
      ({ documentId }: { documentId: string }) => useWorkspaceDocumentAuthoring({
        documentId,
        surface: "build",
        kind: "worldbuilding_source",
      }),
      { initialProps: { documentId: BUILD_DOC_ID } },
    );

    await waitFor(() => {
      expect(result.current.phase).toBe("loading");
    });

    rerender({ documentId: DOC_B });

    await waitFor(() => {
      expect(releaseB).toBeTypeOf("function");
    });

    await act(async () => {
      releaseB?.(buildSnapshot({
        record: fixtureWorkspaceDocumentRecord({
          document_id: DOC_B,
          kind: "worldbuilding_source",
          campaign_id: "eldyrwild",
          target_session: null,
          revision: 5,
          content_status: "draft",
          title: "Doc B",
        }),
        markdown: "# Doc B\n",
        content_sha256: "sha-b",
        loaded_revision: 5,
      }));
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
      expect(result.current.record?.document_id).toBe(DOC_B);
    });

    await act(async () => {
      releaseA?.(buildSnapshot({
        record: fixtureWorkspaceDocumentRecord({
          document_id: BUILD_DOC_ID,
          kind: "worldbuilding_source",
          campaign_id: "eldyrwild",
          target_session: null,
          revision: 9,
          content_status: "committed",
          title: "Stale Doc A",
        }),
        markdown: "# Stale A\n",
        content_sha256: "sha-stale-a",
        loaded_revision: 9,
      }));
    });

    await act(async () => {
      await Promise.resolve();
    });

    expect(result.current.record?.document_id).toBe(DOC_B);
    expect(result.current.record?.title).not.toBe("Stale Doc A");
    expect(result.current.snapshot?.loaded_revision).toBe(5);
  });

  it("preserves an edit made while prepare is pending through successful verification as ready_dirty", async () => {
    let releasePrepare: ((value: Awaited<ReturnType<typeof prepareTiptapMarkdownWrite>>) => void) | undefined;
    vi.mocked(prepareTiptapMarkdownWrite).mockImplementationOnce(() => new Promise((resolve) => {
      releasePrepare = resolve;
    }));
    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(buildSnapshot())
      .mockResolvedValueOnce(verificationSnapshotForRevision(2, "sha-committed", "fp-committed"));

    const editor = createEditor("Build Source");
    const documentKeyAtReady = { current: "" };
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });
    documentKeyAtReady.current = result.current.documentKey;

    let savePromise: Promise<void> | undefined;
    act(() => {
      savePromise = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("preparing");
    });

    act(() => {
      editor.editTo("Build Source plus late prepare edit");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });
    await waitFor(() => {
      expect(result.current.dirty).toBe(true);
    });

    await act(async () => {
      releasePrepare?.({
        schema_version: "dmb_tiptap_markdown_write_prepare_v1",
        document_id: BUILD_DOC_ID,
        title: "Build Source",
        target_relpath: "out/workspace/worldbuilding/build.md",
        target_display_path: "out/workspace/worldbuilding/build.md",
        registry_revision: 1,
        file_exists: false,
        writer_ok: true,
        writer_phase: "prepare",
        writer_confirm_token: "confirm-token",
        writer_diff: "+# Build Source\n",
        warnings: [],
        diagnostics: [],
      });
      await savePromise;
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_dirty");
    });
    expect(result.current.dirty).toBe(true);
    expect(result.current.documentKey).toBe(documentKeyAtReady.current);
    const stored = JSON.parse(window.localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID))!);
    expect(stored.base_revision).toBe(2);
    expect(stored.dirty).toBe(true);
    expect(stored.exported_markdown).toContain("late prepare edit");
    expect(result.current.editorContent).toEqual(editor.getJSON());
  });

  it.each(["bundled", "separate", "direct"] as const)("preserves a late edit with %s verification", async (mode) => {
    let releaseCommit: ((value: ReturnType<typeof commitReceiptForRevision>) => void) | undefined;
    const write = mode === "direct" ? saveAuthoredPage : commitTiptapMarkdownWrite;
    vi.mocked(write).mockImplementationOnce(() => new Promise((resolve) => {
      releaseCommit = resolve;
    }));
    const base = buildSnapshot(mode === "direct" ? {
      supports_direct_page_save: true, working_copy_revision: 7,
    } : {});
    base.record.world_id = "world";
    base.record.require_processing_intent = true;
    const verification = verificationSnapshotForRevision(2, "sha-committed", "fp-committed");
    verification.record.world_id = "world";
    verification.record.require_processing_intent = true;
    verification.committed_content_sha256 = verification.content_sha256;
    vi.mocked(getWorkspaceDocumentSnapshot)
      .mockResolvedValueOnce(base)
      .mockResolvedValueOnce(verification);

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });
    const documentKeyBefore = result.current.documentKey;

    let savePromise: Promise<void> | undefined;
    act(() => {
      savePromise = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("committing");
    });

    act(() => {
      editor.editTo("Build Source plus late commit edit");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });

    await act(async () => {
      const receipt = commitReceiptForRevision(2, "sha-committed", "fp-committed");
      releaseCommit?.(mode === "separate" ? receipt : { ...receipt, verified_page_snapshot: verification });
      await savePromise;
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_dirty");
    });
    expect(result.current.dirty).toBe(true);
    expect(result.current.documentKey).toBe(documentKeyBefore);
    const stored = JSON.parse(window.localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID))!);
    expect(stored.base_revision).toBe(2);
    expect(stored.exported_markdown).toContain("late commit edit");
    expect(stored.dirty).toBe(true);
    if (mode === "direct") {
      expect(prepareTiptapMarkdownWrite).not.toHaveBeenCalled();
      expect(commitTiptapMarkdownWrite).not.toHaveBeenCalled();
      expect(saveAuthoredPage).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
        document_id: BUILD_DOC_ID, world_id: "world", expected_revision: 1,
        expected_working_copy_revision: 7,
      }));
      expect(vi.mocked(saveAuthoredPage).mock.calls[0][0].canRetryExactPageCommit?.()).toBe(false);
    } else {
      expect(commitTiptapMarkdownWrite).toHaveBeenCalledWith(expect.objectContaining({ verifyPageSave: true }));
    }
    expect(getWorkspaceDocumentSnapshot).toHaveBeenCalledTimes(mode === "separate" ? 2 : 1);
  });

  it("keeps a late commit-pending edit dirty when the commit fails", async () => {
    let releaseCommit: ((error: Error) => void) | undefined;
    vi.mocked(commitTiptapMarkdownWrite).mockImplementationOnce(() => new Promise((_resolve, reject) => {
      releaseCommit = reject;
    }));

    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });

    let savePromise: Promise<void> | undefined;
    act(() => {
      savePromise = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("committing");
    });

    act(() => {
      editor.editTo("Survives commit failure");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });

    await act(async () => {
      releaseCommit?.(new Error("commit failed after late edit"));
      await savePromise;
    });

    await waitFor(() => {
      expect(result.current.phase).toBe("save_error");
    });
    expect(result.current.dirty).toBe(true);
    expect(result.current.error).toMatch(/commit failed after late edit/);
    const stored = window.localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID));
    expect(stored).toContain("Survives commit failure");
  });

  it("ignores document A commit after switching to document B", async () => {
    const DOC_B = "22222222-2222-4222-8222-222222222222";
    let releaseCommitA: ((value: ReturnType<typeof commitReceiptForRevision>) => void) | undefined;

    vi.mocked(getWorkspaceDocumentSnapshot).mockImplementation(async (documentId: string) => {
      if (documentId === BUILD_DOC_ID) {
        return buildSnapshot();
      }
      return buildSnapshot({
        record: fixtureWorkspaceDocumentRecord({
          document_id: DOC_B,
          kind: "worldbuilding_source",
          campaign_id: "eldyrwild",
          target_session: null,
          revision: 5,
          content_status: "draft",
          title: "Doc B",
        }),
        markdown: "# Doc B body\n",
        content_sha256: "sha-b",
        loaded_revision: 5,
      });
    });
    vi.mocked(commitTiptapMarkdownWrite).mockImplementationOnce(() => new Promise((resolve) => {
      releaseCommitA = resolve;
    }));

    const editor = createEditor("Build Source");
    const { result, rerender } = renderHook(
      ({ documentId }: { documentId: string }) => useWorkspaceDocumentAuthoring({
        documentId,
        surface: "build",
        kind: "worldbuilding_source",
      }),
      { initialProps: { documentId: BUILD_DOC_ID } },
    );

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });

    let saveA: Promise<void> | undefined;
    act(() => {
      saveA = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("committing");
    });

    rerender({ documentId: DOC_B });
    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
      expect(result.current.record?.document_id).toBe(DOC_B);
    });
    const bStoredBefore = window.localStorage.getItem(workspaceDocumentStorageKey(DOC_B));

    await act(async () => {
      releaseCommitA?.(commitReceiptForRevision(2, "sha-a", "fp-a"));
      await saveA;
    });

    expect(result.current.record?.document_id).toBe(DOC_B);
    expect(result.current.snapshot?.loaded_revision).toBe(5);
    expect(result.current.lastCommitReceipt).toBeNull();
    expect(window.localStorage.getItem(workspaceDocumentStorageKey(DOC_B))).toBe(bStoredBefore);

    const editorB = createEditor("Doc B body");
    act(() => {
      result.current.setEditor(editorB);
      result.current.markDirty();
    });
    vi.mocked(prepareTiptapMarkdownWrite).mockClear();
    vi.mocked(commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_B,
      title: "Doc B",
      target_relpath: "out/workspace/worldbuilding/b.md",
      target_display_path: "out/workspace/worldbuilding/b.md",
      registry_revision: 6,
      committed_revision: 6,
      committed_record: fixtureWorkspaceDocumentRecord({
        document_id: DOC_B,
        kind: "worldbuilding_source",
        revision: 6,
        content_status: "committed",
        title: "Doc B",
      }),
      normalized_content_sha256: "sha-b-6",
      writer_ok: true,
      bytes_written: 10,
      file_fingerprint: "fp-b-6",
      diagnostics: [],
    });
    await act(async () => {
      await result.current.saveMarkdown();
    });
    expect(prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ document_id: DOC_B, expected_revision: 5 }),
    );
  });

  it("does not start document A commit after switching to B while A's prepare is pending", async () => {
    const DOC_B = "33333333-3333-4333-8333-333333333333";
    let releasePrepareA: ((value: Awaited<ReturnType<typeof prepareTiptapMarkdownWrite>>) => void) | undefined;

    vi.mocked(getWorkspaceDocumentSnapshot).mockImplementation(async (documentId: string) => {
      if (documentId === BUILD_DOC_ID) {
        return buildSnapshot();
      }
      return buildSnapshot({
        record: fixtureWorkspaceDocumentRecord({
          document_id: DOC_B,
          kind: "worldbuilding_source",
          campaign_id: "eldyrwild",
          target_session: null,
          revision: 7,
          content_status: "draft",
          title: "Doc B prepare",
        }),
        markdown: "# Doc B prepare\n",
        content_sha256: "sha-b-prep",
        loaded_revision: 7,
      });
    });
    vi.mocked(prepareTiptapMarkdownWrite).mockImplementationOnce(() => new Promise((resolve) => {
      releasePrepareA = resolve;
    }));
    vi.mocked(commitTiptapMarkdownWrite).mockClear();

    const editor = createEditor("Build Source");
    const { result, rerender } = renderHook(
      ({ documentId }: { documentId: string }) => useWorkspaceDocumentAuthoring({
        documentId,
        surface: "build",
        kind: "worldbuilding_source",
      }),
      { initialProps: { documentId: BUILD_DOC_ID } },
    );

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    act(() => {
      result.current.setEditor(editor);
      result.current.markDirty();
    });

    let saveA: Promise<void> | undefined;
    act(() => {
      saveA = result.current.saveMarkdown();
    });
    await waitFor(() => {
      expect(result.current.phase).toBe("preparing");
    });

    rerender({ documentId: DOC_B });
    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
      expect(result.current.record?.document_id).toBe(DOC_B);
    });

    await act(async () => {
      releasePrepareA?.({
        schema_version: "dmb_tiptap_markdown_write_prepare_v1",
        document_id: BUILD_DOC_ID,
        title: "Build Source",
        target_relpath: "out/workspace/worldbuilding/build.md",
        target_display_path: "out/workspace/worldbuilding/build.md",
        registry_revision: 1,
        file_exists: false,
        writer_ok: true,
        writer_phase: "prepare",
        writer_confirm_token: "stale-a-token",
        writer_diff: "+stale\n",
        warnings: [],
        diagnostics: [],
      });
      await saveA;
    });

    expect(commitTiptapMarkdownWrite).not.toHaveBeenCalled();
    expect(result.current.record?.document_id).toBe(DOC_B);
    expect(result.current.snapshot?.loaded_revision).toBe(7);
    expect(result.current.lastCommitReceipt).toBeNull();
    expect(result.current.phase).toBe("ready_clean");
  });

  it("reopens clean when stale dirty local Markdown is identical to snapshot", async () => {
    const starter = {
      type: "doc",
      content: [{ type: "heading", attrs: { level: 1 }, content: [{ type: "text", text: "Build Source" }] }],
    };
    const stored = buildInitialWorkspaceDocumentLocalState({
      documentId: BUILD_DOC_ID,
      title: "Build Source",
      campaignId: "eldyrwild",
      kind: "worldbuilding_source",
      targetSession: null,
      surface: "build",
      baseRevision: 2,
      baseContentSha256: "sha-committed",
      starterContent: starter,
    });
    stored.dirty = true;
    writeWorkspaceDocumentLocalState(window.localStorage, stored);

    vi.mocked(getWorkspaceDocumentSnapshot).mockResolvedValue(buildSnapshot({
      markdown: stored.exported_markdown,
      content_sha256: "sha-committed",
      loaded_revision: 2,
      file_exists: true,
      file_fingerprint: "fp-committed",
      record: fixtureWorkspaceDocumentRecord({
        document_id: BUILD_DOC_ID,
        kind: "worldbuilding_source",
        campaign_id: "eldyrwild",
        target_session: null,
        revision: 2,
        content_status: "committed",
      }),
    }));

    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    expect(result.current.dirty).toBe(false);
    expect(result.current.statusLabel).not.toMatch(/Unsaved local changes/i);
    expect(result.current.snapshot?.loaded_revision).toBe(2);

    const rewritten = JSON.parse(
      window.localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID))!,
    );
    expect(rewritten.dirty).toBe(false);
  });

  it("does not re-dirty on editor update when Markdown still matches the snapshot", async () => {
    vi.mocked(getWorkspaceDocumentSnapshot).mockResolvedValue(buildSnapshot({
      markdown: "Build Source\n",
    }));
    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => {
      expect(result.current.phase).toBe("ready_clean");
    });
    act(() => {
      result.current.setEditor(editor);
    });

    act(() => {
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });

    expect(result.current.dirty).toBe(false);
    expect(result.current.phase).toBe("ready_clean");
    expect(result.current.statusLabel).not.toMatch(/Unsaved local changes/i);
    const stored = JSON.parse(
      window.localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID))!,
    );
    expect(stored.dirty).toBe(false);
  });

  it("adopts metadata-only revision while preserving dirty body and documentKey", async () => {
    const editor = createEditor("Build Source");
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));

    await waitFor(() => expect(result.current.phase).toBe("ready_clean"));
    act(() => {
      result.current.setEditor(editor);
    });
    act(() => {
      editor.editTo("The western warehouse is empty during festival season.");
      result.current.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
    });
    expect(result.current.dirty).toBe(true);
    const documentKeyBefore = result.current.documentKey;
    const shaBefore = result.current.snapshot?.content_sha256;
    const bodyBefore = result.current.editorContent;

    const renamed = fixtureWorkspaceDocumentRecord({
      document_id: BUILD_DOC_ID,
      kind: "worldbuilding_source",
      campaign_id: "eldyrwild",
      title: "Ironveil Manufactory Grounds",
      revision: 2,
      content_status: "draft",
    });

    let adopted!: ReturnType<typeof result.current.adoptMetadataUpdate>;
    act(() => {
      adopted = result.current.adoptMetadataUpdate({
        previousRevision: 1,
        record: renamed,
      });
    });

    expect(adopted).toEqual({ ok: true, record: renamed });
    expect(result.current.documentKey).toBe(documentKeyBefore);
    expect(result.current.dirty).toBe(true);
    expect(result.current.snapshot?.loaded_revision).toBe(2);
    expect(result.current.snapshot?.content_sha256).toBe(shaBefore);
    expect(result.current.snapshot?.markdown).toBe("# Build Source\n");
    expect(result.current.record?.title).toBe("Ironveil Manufactory Grounds");
    expect(result.current.editorContent).toEqual(bodyBefore);
    expect(result.current.localAdmission?.baseRevision).toBe(2);
    expect(result.current.localAdmission?.baseContentSha256).toBe(shaBefore);

    vi.mocked(prepareTiptapMarkdownWrite).mockImplementation(async (request) => {
      expect(request.expected_revision).toBe(2);
      return {
        schema_version: "dmb_tiptap_markdown_write_prepare_v1",
        document_id: BUILD_DOC_ID,
        title: "Ironveil Manufactory Grounds",
        target_relpath: "out/workspace/worldbuilding/build.md",
        target_display_path: "out/workspace/worldbuilding/build.md",
        registry_revision: 2,
        file_exists: false,
        writer_ok: true,
        writer_phase: "prepare",
        writer_confirm_token: "confirm-token",
        writer_diff: "+edited\n",
        warnings: [],
        diagnostics: [],
      };
    });
    vi.mocked(commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: BUILD_DOC_ID,
      title: "Ironveil Manufactory Grounds",
      target_relpath: "out/workspace/worldbuilding/build.md",
      target_display_path: "out/workspace/worldbuilding/build.md",
      registry_revision: 3,
      committed_revision: 3,
      committed_record: fixtureWorkspaceDocumentRecord({
        document_id: BUILD_DOC_ID,
        kind: "worldbuilding_source",
        title: "Ironveil Manufactory Grounds",
        revision: 3,
        content_status: "committed",
      }),
      normalized_content_sha256: "sha-after-save",
      writer_ok: true,
      bytes_written: 64,
      file_fingerprint: "fp-after-save",
      diagnostics: [],
    });
    vi.mocked(getWorkspaceDocumentSnapshot).mockResolvedValue(buildSnapshot({
      record: fixtureWorkspaceDocumentRecord({
        document_id: BUILD_DOC_ID,
        kind: "worldbuilding_source",
        title: "Ironveil Manufactory Grounds",
        revision: 3,
        content_status: "committed",
      }),
      markdown: "The western warehouse is empty during festival season.\n",
      content_sha256: "sha-after-save",
      file_fingerprint: "fp-after-save",
      file_exists: true,
      loaded_revision: 3,
    }));

    await act(async () => {
      await result.current.saveMarkdown();
    });
    await waitFor(() => expect(result.current.dirty).toBe(false));
    expect(prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ expected_revision: 2 }),
    );
  });

  it("rejects metadata adoption that violates successor revision", async () => {
    const { result } = renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID,
      surface: "build",
      kind: "worldbuilding_source",
    }));
    await waitFor(() => expect(result.current.phase).toBe("ready_clean"));

    let adopted!: ReturnType<typeof result.current.adoptMetadataUpdate>;
    act(() => {
      adopted = result.current.adoptMetadataUpdate({
        previousRevision: 1,
        record: fixtureWorkspaceDocumentRecord({
          document_id: BUILD_DOC_ID,
          kind: "worldbuilding_source",
          revision: 4,
        }),
      });
    });
    expect(adopted.ok).toBe(false);
    expect(result.current.snapshot?.loaded_revision).toBe(1);
  });
});

describe("saved passage refresh", () => {
  const committed = (revision: number) => {
    const text = revision !== 2 ? "Two lamps." : "Four lamps.";
    const digest = String(revision).repeat(64);
    const base = buildSnapshot();
    return buildSnapshot({record:{...base.record,world_id:"world",revision,content_status:"committed"},
      loaded_revision:revision, markdown:text, committed_markdown:text,
      content_sha256:digest, committed_content_sha256:digest});
  };

  it("adopts the same clean receipt in both tabs for edit and Undo", async () => {
    localStorage.clear();
    const key = workspaceDocumentStorageKey(BUILD_DOC_ID);
    const readSnapshot = vi.fn().mockResolvedValue(committed(1));
    const open = () => renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID, surface: "build", kind: "worldbuilding_source", readSnapshot,
    }));
    const first = open();
    await waitFor(() => expect(first.result.current.phase).toBe("ready_clean"));
    const peer = open();
    await waitFor(() => expect(peer.result.current.phase).toBe("ready_clean"));
    for (const revision of [2, 3]) {
      const next = committed(revision);
      readSnapshot.mockResolvedValue(next);
      const [leader, follower] = revision === 2 ? [first, peer] : [peer, first];
      await act(async () => { await leader.result.current.refreshSavedPassage("world", () => true); });
      const saved = localStorage.getItem(key);
      await act(async () => { await follower.result.current.refreshSavedPassage("world", () => true); });
      expect(localStorage.getItem(key)).toBe(saved);
      for (const tab of [first, peer]) {
        expect(tab.result.current.snapshot?.markdown).toBe(next.markdown);
        expect(tab.result.current.snapshot?.loaded_revision).toBe(revision);
        expect(tab.result.current.statusLabel).not.toBe("Local copy needs attention");
      }
    }
  });

  it.each([false, true])("preserves a conversation refresh across a clean peer open (peer edit %s)", async edited => {
    localStorage.clear();
    const key = workspaceDocumentStorageKey(BUILD_DOC_ID);
    const readSnapshot = vi.fn().mockResolvedValueOnce(committed(1)).mockResolvedValueOnce(committed(1))
      .mockResolvedValueOnce(committed(2));
    const open = () => renderHook(() => useWorkspaceDocumentAuthoring({
      documentId: BUILD_DOC_ID, surface: "build", kind: "worldbuilding_source", readSnapshot,
    }));
    const first = open();
    await waitFor(() => expect(first.result.current.phase).toBe("ready_clean"));
    const original = localStorage.getItem(key)!;
    const peer = open();
    await waitFor(() => expect(peer.result.current.phase).toBe("ready_clean"));
    expect(localStorage.getItem(key)).toEqual(original);
    const dirty = JSON.stringify({...JSON.parse(original), dirty: true, exported_markdown: "Unsaved lamps."});
    if (edited) localStorage.setItem(key, dirty);
    await act(async () => { await first.result.current.refreshSavedPassage("world", () => true); });
    expect(first.result.current.snapshot?.markdown).toBe(edited ? "Two lamps." : "Four lamps.");
    if (edited) expect(localStorage.getItem(key)).toBe(dirty);
    else expect(JSON.parse(localStorage.getItem(key)!).base_revision).toBe(2);
  });

  it.each(["clean", "already dirty", "edited during read", "switched", "older", "unavailable"] as const)(
    "accepts only a newer snapshot for the same clean editor (%s)", async scenario => {
      localStorage.clear();
      let resolve!: (snapshot: WorkspaceDocumentSnapshot) => void;
      const readSnapshot = vi.fn().mockResolvedValueOnce(committed(1))
        .mockImplementationOnce(()=>new Promise<WorkspaceDocumentSnapshot>(done=>{resolve=done;}));
      const {result}=renderHook(()=>useWorkspaceDocumentAuthoring({
        documentId:BUILD_DOC_ID,surface:"build",kind:"worldbuilding_source",readSnapshot,
      }));
      await waitFor(()=>expect(result.current.phase).toBe("ready_clean"));
      const key=result.current.documentKey;
      if(scenario==="already dirty") act(()=>result.current.markDirty());
      let active=true;
      const refreshing=result.current.refreshSavedPassage("world",()=>active);
      if(scenario==="edited during read") act(()=>result.current.markDirty());
      if(scenario==="switched") active=false;
      await act(async()=>{
        if (scenario!=="already dirty") resolve(scenario==="unavailable"
          ? {...committed(2),record:{...committed(2).record,world_id:"elsewhere"}}
          : committed(scenario==="older"?1:2));
        await refreshing;
      });
      expect(readSnapshot).toHaveBeenCalledTimes(scenario==="already dirty"?1:2);
      expect(result.current.snapshot?.markdown).toBe(scenario==="clean"?"Four lamps.":"Two lamps.");
      expect(result.current.documentKey===key).toBe(scenario!=="clean");
      expect(result.current.dirty).toBe(["already dirty","edited during read"].includes(scenario));
    });

  it.each(["active","discarded"] as const)("keeps the draft when autosave recovery finds an archive after %s", async status => {
    localStorage.clear();
    const original = committed(1);
    const first = committed(2);
    first.record.require_processing_intent = true;
    first.record.status = status;
    const archived = committed(3);
    original.record.require_processing_intent = true;
    archived.record.require_processing_intent = true;
    archived.record.status = "discarded";
    const readSnapshot = vi.fn().mockResolvedValueOnce(original).mockResolvedValueOnce(first);
    if (status==="active") readSnapshot.mockResolvedValueOnce(archived);
    readSnapshot.mockRejectedValue(new Error("offline"));
    const prepareWrite = vi.fn().mockRejectedValue(new Error("stale"));
    const {result}=renderHook(()=>useWorkspaceDocumentAuthoring({
      documentId:BUILD_DOC_ID,surface:"build",kind:"worldbuilding_source",readSnapshot,prepareWrite,
    }));
    await waitFor(()=>expect(result.current.phase).toBe("ready_clean"));
    const editor = createEditor("Unsaved text");
    act(()=>result.current.setEditor(editor));
    act(()=>result.current.handleEditorUpdate(editor.getJSON(),editor,{programmatic:false}));
    const key = result.current.documentKey;
    await act(async()=>{await result.current.saveMarkdown();});
    expect(result.current.phase).toBe("save_error");
    expect(result.current.error).toMatch(/archived/);
    expect(result.current.documentKey).toBe(key);
    expect(result.current.dirty).toBe(true);
    expect(result.current.saveDisabled).toBe(true);
    expect(localStorage.getItem(workspaceDocumentStorageKey(BUILD_DOC_ID))).toContain("Unsaved text");
    await act(async()=>{await result.current.saveMarkdown();});
    expect(prepareWrite).toHaveBeenCalledTimes(1);
    expect(readSnapshot).toHaveBeenCalledTimes(status==="active"?3:2);
  });

  it.each(["clean", "dirty", "switched", "wrong world", "wrong page", "stale", "inconsistent"] as const)(
    "retires only the clean editor on verified archive (%s)", async scenario => {
      localStorage.clear();
      let resolve!: (snapshot: WorkspaceDocumentSnapshot) => void;
      const readSnapshot = vi.fn().mockResolvedValueOnce(committed(1))
        .mockImplementationOnce(()=>new Promise<WorkspaceDocumentSnapshot>(done=>{resolve=done;}));
      const {result}=renderHook(()=>useWorkspaceDocumentAuthoring({
        documentId:BUILD_DOC_ID,surface:"build",kind:"worldbuilding_source",readSnapshot,
      }));
      await waitFor(()=>expect(result.current.phase).toBe("ready_clean"));
      const stored = {...localStorage};
      let current = true;
      const refreshing = result.current.refreshSavedPassage("world",()=>current);
      if (scenario==="dirty") act(()=>result.current.markDirty());
      if (scenario==="switched") current = false;
      const next = committed(scenario==="stale"?1:2);
      next.record.status = "discarded";
      if (scenario==="wrong world") next.record.world_id = "other";
      if (scenario==="wrong page") next.record.document_id = "other";
      if (scenario==="inconsistent") next.record.revision = 3;
      await act(async()=>{ resolve(next); await refreshing; });
      if (scenario==="clean") {
        expect(result.current.phase).toBe("load_error");
        expect(result.current.error).toMatch(/archived/);
        expect(result.current.record).toBeNull();
        expect(result.current.saveDisabled).toBe(true);
        expect({...localStorage}).toEqual(stored);
      } else {
        expect(result.current.snapshot?.markdown).toBe("Two lamps.");
        expect(result.current.dirty).toBe(scenario==="dirty");
      }
    });

  it.each([true,false])("keeps the newest overlapping refresh (first read finishes first: %s)",async first=>{
    localStorage.clear();
    const finish: Array<(snapshot:WorkspaceDocumentSnapshot)=>void>=[];
    const readSnapshot=vi.fn().mockResolvedValueOnce(committed(1))
      .mockImplementation(()=>new Promise<WorkspaceDocumentSnapshot>(done=>finish.push(done)));
    const {result}=renderHook(()=>useWorkspaceDocumentAuthoring({
      documentId:BUILD_DOC_ID,surface:"build",kind:"worldbuilding_source",readSnapshot,
    }));
    await waitFor(()=>expect(result.current.phase).toBe("ready_clean"));
    const reads=[0,1].map(()=>result.current.refreshSavedPassage("world",()=>true));
    for(const i of first?[0,1]:[1,0]) {
      await act(async()=>{finish[i]!(committed(i+2));await reads[i];});
    }
    expect(result.current.snapshot?.loaded_revision).toBe(3);
  });
});
