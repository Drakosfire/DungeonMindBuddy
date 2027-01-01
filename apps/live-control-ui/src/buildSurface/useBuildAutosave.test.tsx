import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { MarkdownCanvasSessionValue } from "../markdownCanvas/MarkdownCanvasSession";
import {useBuildSettings} from "./useBuildSettings";
import { buildSavedAt, useBuildAutosave } from "./useBuildAutosave";

const DOC_ID = "11111111-1111-4111-8111-111111111111";
const SAVED_AT = "2026-10-18T19:30:00.000Z";

function makeSession(overrides: Partial<MarkdownCanvasSessionValue> = {}): MarkdownCanvasSessionValue {
  const record = {
    document_id: DOC_ID,
    kind: "worldbuilding_source",
    content_status: "committed",
    revision: 4,
    updated_at: SAVED_AT,
  } as MarkdownCanvasSessionValue["record"];
  const snapshot = {
    record,
    loaded_revision: 4,
    content_sha256: "sha-4",
  } as MarkdownCanvasSessionValue["snapshot"];
  return {
    documentId: DOC_ID,
    documentKey: `${DOC_ID}:4`,
    phase: "ready_clean",
    record,
    snapshot,
    dirty: false,
    error: null,
    saveDisabled: true,
    saveDisabledReason: "No unsaved changes.",
    activeCommand: null,
    editor: {
      isDestroyed: false,
      on: () => undefined,
      off: () => undefined,
    } as unknown as MarkdownCanvasSessionValue["editor"],
    saveMarkdown: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  } as unknown as MarkdownCanvasSessionValue;
}

describe("useBuildAutosave", () => {
  afterEach(() => vi.useRealTimers());

  it("advances pending settings only with a verified local body receipt", async () => {
    vi.useFakeTimers();
    sessionStorage.clear();
    const initial = makeSession({phase:"committing",lastCommitReceipt:null});
    const record = {...initial.record!,world_id:"garden",title:"Original",require_processing_intent:true};
    const update = vi.fn().mockResolvedValue({ok:true,value:{...record,title:"Mine",revision:6}});
    const start = {...initial, record, updateDocumentMetadata:update};
    const view = renderHook((value:MarkdownCanvasSessionValue) => useBuildSettings(value),{
      initialProps:start as MarkdownCanvasSessionValue,
    });
    act(()=>view.result.current!.change({title:"Mine"}));
    const committed = {...record,revision:5};
    view.rerender({...start,phase:"ready_clean",record:committed,lastCommitReceipt:{
      document_id:DOC_ID,committed_record:committed,committed_revision:5,
    } as MarkdownCanvasSessionValue["lastCommitReceipt"]});
    await act(async()=>{await vi.advanceTimersByTimeAsync(700);});
    expect(update).toHaveBeenCalledExactlyOnceWith({title:"Mine"});
    view.unmount();
    sessionStorage.clear();
  });

  it.each(["resolve","reload","unexpected revision"])("freezes unacknowledged settings across a conflicting body save (%s)", async outcome => {
    vi.useFakeTimers();
    sessionStorage.clear();
    const initial = makeSession({phase:"committing",lastCommitReceipt:null});
    const record = {...initial.record!,world_id:"garden",title:"Original",require_processing_intent:true};
    const update = vi.fn().mockResolvedValue({ok:true,value:{...record,title:"Mine",revision:6}});
    const start = {...initial, record, updateDocumentMetadata:update};
    const replacement = {...start,phase:"ready_clean" as const,record:{...record,title:"Theirs",revision:5}};
    const owner = (value:MarkdownCanvasSessionValue) => useBuildSettings(value);
    const view = renderHook(owner,{initialProps:start as MarkdownCanvasSessionValue});
    act(()=>view.result.current!.change({title:"Mine"}));
    if (outcome !== "unexpected revision") {
      view.rerender({...replacement,phase:"conflict"});
      expect(view.result.current?.failed).toBe(true);
    }
    view.rerender(replacement);
    await act(async()=>{await vi.advanceTimersByTimeAsync(1200);});
    expect(update).not.toHaveBeenCalled();
    expect(JSON.parse(sessionStorage.getItem(sessionStorage.key(0)!)!).revision).toBe(4);
    if (outcome === "reload") view.unmount();
    const active = outcome === "reload" ? renderHook(owner,{initialProps:replacement as MarkdownCanvasSessionValue}) : view;
    await act(async()=>{await vi.advanceTimersByTimeAsync(1200);});
    expect(active.result.current?.fields.title).toBe("Mine");
    expect(active.result.current?.failed).toBe(true);
    expect(update).not.toHaveBeenCalled();
    act(()=>active.result.current!.retry());
    await act(async()=>{await vi.advanceTimersByTimeAsync(700);});
    expect(update).toHaveBeenCalledExactlyOnceWith({title:"Mine"});
    active.unmount();
    sessionStorage.clear();
  });

  it("bounds continuous typing without writing offline or on the wrong document", async () => {
    vi.useFakeTimers();
    let update = () => {};
    const session = makeSession({phase:"ready_dirty", dirty:true, saveDisabled:false});
    session.record!.require_processing_intent = true;
    session.editor!.on = vi.fn((_event, listener) => { update = listener as () => void; return session.editor!; });
    const {rerender} = renderHook(({value}) => useBuildAutosave(value), {initialProps:{value:session}});
    for (let i = 0; i < 10; i++) {
      await act(async () => { await vi.advanceTimersByTimeAsync(500); update(); });
    }
    expect(session.saveMarkdown).toHaveBeenCalledTimes(1);
    rerender({value:{...session, settings:{offline:true} as MarkdownCanvasSessionValue["settings"]}});
    await act(async () => { await vi.advanceTimersByTimeAsync(5500); });
    rerender({value:{...session, documentId:"other"}});
    await act(async () => { await vi.advanceTimersByTimeAsync(5500); });
    expect(session.saveMarkdown).toHaveBeenCalledTimes(1);
  });

  it("keeps a recovered protected draft out of autosave", async () => {
    vi.useFakeTimers();
    const session = makeSession({
      phase: "ready_dirty", dirty: true, saveDisabled: false, manualSaveRequired: true,
    });
    renderHook(() => useBuildAutosave(session));
    await act(async () => { await vi.advanceTimersByTimeAsync(2000); });
    expect(session.saveMarkdown).not.toHaveBeenCalled();
  });

  it("debounces dirty edits through the shared save command and reports the durable snapshot time", async () => {
    vi.useFakeTimers();
    const session = makeSession();
    const dirtySession = makeSession({
      phase: "ready_dirty",
      dirty: true,
      saveDisabled: false,
      saveDisabledReason: null,
    });
    const { result, rerender } = renderHook(({ value }) => useBuildAutosave(value), {
      initialProps: { value: session },
    });

    expect(result.current).toBe("saved");
    expect(buildSavedAt(session)).toBe(SAVED_AT);
    rerender({ value: dirtySession });
    expect(result.current).toBe("unsaved");

    await act(async () => { await vi.advanceTimersByTimeAsync(799); });
    expect(dirtySession.saveMarkdown).not.toHaveBeenCalled();
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(dirtySession.saveMarkdown).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["isolated enrolled", true, false, false, 350],
    ["typing enrolled", true, true, false, 800],
    ["legacy", false, false, false, 800],
    ["in composition", true, false, true, 800],
  ] as const)("uses the matching quiet period for an %s edit", async (_, enrolled, typing, composing, delay) => {
    vi.useFakeTimers();
    let update = () => {};
    const editor = {
      isDestroyed: false,
      view: { composing },
      on: (_event: string, listener: () => void) => { update = listener; },
      off: () => { update = () => {}; },
    } as unknown as MarkdownCanvasSessionValue["editor"];
    const clean = makeSession({ editor });
    clean.record!.require_processing_intent = enrolled;
    const dirty = { ...clean, phase: "ready_dirty" as const, dirty: true, saveDisabled: false };
    const { result, rerender } = renderHook(useBuildAutosave, { initialProps: clean });

    act(() => update());
    rerender(dirty);
    expect(result.current).toBe("unsaved");
    if (typing) {
      await act(async () => { await vi.advanceTimersByTimeAsync(250); });
      act(() => update());
    }

    await act(async () => { await vi.advanceTimersByTimeAsync(delay - 1); });
    expect(dirty.saveMarkdown).not.toHaveBeenCalled();
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(dirty.saveMarkdown).toHaveBeenCalledTimes(1);
    expect(result.current).toBe("unsaved");
  });

  it("restarts the quiet period on every mounted editor transaction", async () => {
    vi.useFakeTimers();
    let onUpdate: (() => void) | null = null;
    const editor = {
      isDestroyed: false,
      on: (_event: string, listener: () => void) => { onUpdate = listener; },
      off: () => { onUpdate = null; },
    } as unknown as MarkdownCanvasSessionValue["editor"];
    const clean = makeSession({ editor });
    const dirty = makeSession({ editor, phase: "ready_dirty", dirty: true, saveDisabled: false });
    const { rerender } = renderHook(({ value }) => useBuildAutosave(value), {
      initialProps: { value: clean },
    });
    rerender({ value: dirty });

    await act(async () => { await vi.advanceTimersByTimeAsync(650); });
    act(() => onUpdate?.());
    await act(async () => { await vi.advanceTimersByTimeAsync(750); });
    expect(dirty.saveMarkdown).not.toHaveBeenCalled();
    await act(async () => { await vi.advanceTimersByTimeAsync(50); });
    expect(dirty.saveMarkdown).toHaveBeenCalledTimes(1);
  });

  it("does not autosave an edit behind an authoring or recovery guard", async () => {
    vi.useFakeTimers();
    const guarded = makeSession({
      phase: "ready_dirty",
      dirty: true,
      saveDisabled: true,
      saveDisabledReason: "Review the protected source before saving.",
      exportedMarkdownAuthoritative: true,
    });
    const { result } = renderHook(() => useBuildAutosave(guarded));

    expect(result.current).toBe("needs-attention");
    await act(async () => { await vi.advanceTimersByTimeAsync(2_000); });
    expect(guarded.saveMarkdown).not.toHaveBeenCalled();
  });

  it("waits for an active document command to settle before scheduling the save", async () => {
    vi.useFakeTimers();
    const busy = makeSession({
      phase: "ready_dirty",
      dirty: true,
      saveDisabled: true,
      saveDisabledReason: "Wait for the current document action to finish.",
      activeCommand: { id: "document.metadata.update", documentId: DOC_ID, startedAt: Date.now() },
    });
    const ready = makeSession({ phase: "ready_dirty", dirty: true, saveDisabled: false });
    const { result, rerender } = renderHook(({ value }) => useBuildAutosave(value), {
      initialProps: { value: busy },
    });

    expect(result.current).toBe("unsaved");
    await act(async () => { await vi.advanceTimersByTimeAsync(1_000); });
    expect(busy.saveMarkdown).not.toHaveBeenCalled();
    rerender({ value: ready });
    await act(async () => { await vi.advanceTimersByTimeAsync(800); });
    expect(ready.saveMarkdown).toHaveBeenCalledTimes(1);
  });

  it("cancels the previous document timer when the selected source changes", async () => {
    vi.useFakeTimers();
    const first = makeSession({ phase: "ready_dirty", dirty: true, saveDisabled: false });
    const second = makeSession({
      documentId: "22222222-2222-4222-8222-222222222222",
      documentKey: "22222222-2222-4222-8222-222222222222:2",
      record: {
        ...first.record!,
        document_id: "22222222-2222-4222-8222-222222222222",
        revision: 2,
      },
      snapshot: {
        ...first.snapshot!,
        record: {
          ...first.snapshot!.record,
          document_id: "22222222-2222-4222-8222-222222222222",
          revision: 2,
        },
        loaded_revision: 2,
      },
      phase: "ready_dirty",
      dirty: true,
      saveDisabled: false,
    });
    const { rerender } = renderHook(({ value }) => useBuildAutosave(value), {
      initialProps: { value: first },
    });

    await act(async () => { await vi.advanceTimersByTimeAsync(400); });
    rerender({ value: second });
    await act(async () => { await vi.advanceTimersByTimeAsync(799); });
    expect(first.saveMarkdown).not.toHaveBeenCalled();
    expect(second.saveMarkdown).not.toHaveBeenCalled();
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(first.saveMarkdown).not.toHaveBeenCalled();
    expect(second.saveMarkdown).toHaveBeenCalledTimes(1);
  });

  it("withholds the durable timestamp when snapshot identity or revision is not verified", () => {
    const session = makeSession({
      snapshot: {
        ...makeSession().snapshot!,
        loaded_revision: 3,
      },
    });
    expect(buildSavedAt(session)).toBeNull();
  });

  it("keeps a clean server draft distinct from a committed save", () => {
    const draftRecord = { ...makeSession().record!, content_status: "draft" as const };
    const draft = makeSession({
      record: draftRecord,
      snapshot: { ...makeSession().snapshot!, record: draftRecord },
    });
    const { result } = renderHook(() => useBuildAutosave(draft));
    expect(result.current).toBe("draft");
    expect(buildSavedAt(draft)).toBeNull();
  });
});
