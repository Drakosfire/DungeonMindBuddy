import { act, fireEvent, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "../api/liveTransport";
import { useWorldIndexingStatus } from "./useWorldIndexingStatus";

vi.mock("../api/liveTransport", () => ({ apiFetch: vi.fn() }));

afterEach(() => {
  vi.resetAllMocks();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

it("refreshes after a save and clears the notice when indexing completes", async () => {
  vi.useFakeTimers();
  const read = vi.mocked(apiFetch)
    .mockResolvedValueOnce({ pending: false })
    .mockResolvedValueOnce({ pending: true })
    .mockResolvedValueOnce({ pending: false });

  const {result} = renderHook(() => useWorldIndexingStatus("river/world", true, "owner"));
  await act(async () => {});
  expect(result.current).toBe(false);
  expect(read).toHaveBeenCalledWith(
    "/api/live/agent/worlds/river%2Fworld/search-publication",
    expect.objectContaining({ cache: "no-store" }),
  );

  await act(async () => { fireEvent(window, new CustomEvent("buddy:search-source-saved", { detail: "river/world" })); });
  expect(result.current).toBe(true);

  await act(async () => vi.advanceTimersByTimeAsync(1_999));
  expect(result.current).toBe(true);
  expect(read).toHaveBeenCalledTimes(2);
  await act(async () => vi.advanceTimersByTimeAsync(1));
  expect(result.current).toBe(false);
  await act(async () => vi.advanceTimersByTimeAsync(10_000));
  expect(read).toHaveBeenCalledTimes(3);
});

it("uses the earlier check once per save and then returns to the regular interval", async () => {
  vi.useFakeTimers();
  const read = vi.mocked(apiFetch)
    .mockResolvedValueOnce({ pending_saved_changes: true })
    .mockResolvedValueOnce({ pending_saved_changes: true })
    .mockResolvedValueOnce({ pending_saved_changes: false });
  const { result } = renderHook(() => useWorldIndexingStatus("river", false, "owner"));

  await act(async () => { fireEvent(window, new CustomEvent("buddy:search-source-saved", { detail: "river" })); });
  await act(async () => vi.advanceTimersByTimeAsync(2_000));
  expect(result.current).toBe(true);
  expect(read).toHaveBeenCalledTimes(2);

  await act(async () => vi.advanceTimersByTimeAsync(4_999));
  expect(read).toHaveBeenCalledTimes(2);
  await act(async () => vi.advanceTimersByTimeAsync(1));
  expect(result.current).toBe(false);
  expect(read).toHaveBeenCalledTimes(3);
});

it("replaces the earlier scheduled check when a newer save is acknowledged", async () => {
  vi.useFakeTimers();
  const read = vi.mocked(apiFetch)
    .mockResolvedValueOnce({ pending_saved_changes: true })
    .mockResolvedValueOnce({ pending_saved_changes: false });
  const { result } = renderHook(() => useWorldIndexingStatus("river", false, "owner"));

  await act(async () => { fireEvent(window, new CustomEvent("buddy:search-source-saved", { detail: "river" })); });
  await act(async () => vi.advanceTimersByTimeAsync(1_000));
  expect(result.current).toBe(true);
  await act(async () => { fireEvent(window, new CustomEvent("buddy:search-source-saved", { detail: "river" })); });
  expect(result.current).toBe(false);

  await act(async () => vi.advanceTimersByTimeAsync(10_000));
  expect(read).toHaveBeenCalledTimes(2);
});

it("keeps the active indexing check when an Adventure or a different World's source saves", async () => {
  vi.useFakeTimers();
  const read = vi.mocked(apiFetch)
    .mockResolvedValueOnce({ pending: true })
    .mockResolvedValueOnce({ pending: false });
  const {result} = renderHook(() => useWorldIndexingStatus("river", true, "owner"));
  await act(async () => {});
  expect(result.current).toBe(true);

  await act(async () => {
    fireEvent(window, new CustomEvent("buddy:document-saved", { detail: "adventure" }));
    fireEvent(window, new CustomEvent("buddy:search-source-saved", { detail: "other" }));
    await vi.advanceTimersByTimeAsync(4_999);
  });
  expect(read).toHaveBeenCalledOnce();
  expect(result.current).toBe(true);
  await act(async () => vi.advanceTimersByTimeAsync(1));
  expect(read).toHaveBeenCalledTimes(2);
  expect(result.current).toBe(false);
});

it("discards a status read when leaving its World", async () => {
  let complete: ((value: { pending: boolean }) => void) | undefined;
  const read = vi.mocked(apiFetch)
    .mockImplementationOnce(() => new Promise(resolve => { complete = resolve; }))
    .mockResolvedValueOnce({ pending: false });

  const {result, rerender} = renderHook(({worldId}) => useWorldIndexingStatus(worldId, true, "owner"),
    {initialProps: {worldId: "river"}});
  const originalSignal = read.mock.calls[0]?.[1]?.signal;
  await act(async () => rerender({worldId: "other"}));
  expect(originalSignal?.aborted).toBe(true);
  await act(async () => complete?.({ pending: true }));
  expect(result.current).toBe(false);
});

it("checks after saving without opening a local session on mount", async () => {
  const read = vi.mocked(apiFetch).mockResolvedValueOnce({ pending: true });
  const {result} = renderHook(() => useWorldIndexingStatus("river", false, null));
  expect(read).not.toHaveBeenCalled();
  await act(async () => { fireEvent(window, new CustomEvent("buddy:search-source-saved", { detail: "river" })); });
  expect(result.current).toBe(true);
});


it("stops polling binding rechecks and starts again after a new save", async () => {
  vi.useFakeTimers();
  const read = vi.mocked(apiFetch)
    .mockResolvedValueOnce({ pending: true, pending_saved_changes: false })
    .mockResolvedValueOnce({ pending: true, pending_saved_changes: true })
    .mockResolvedValueOnce({ pending: true, pending_saved_changes: false });

  const { result } = renderHook(() => useWorldIndexingStatus("river", true, "owner"));
  await act(async () => vi.advanceTimersByTimeAsync(60_000));
  expect(read).toHaveBeenCalledTimes(1);
  expect(result.current).toBe(false);

  await act(async () => { fireEvent(window, new CustomEvent("buddy:search-source-saved", { detail: "river" })); });
  expect(result.current).toBe(true);
  await act(async () => vi.advanceTimersByTimeAsync(60_000));
  expect(result.current).toBe(false);
  expect(read).toHaveBeenCalledTimes(3);
});

it("suspends pending polls in a hidden tab and shares the visibility and focus refresh", async () => {
  vi.useFakeTimers();
  const hidden = vi.spyOn(document, "hidden", "get").mockReturnValue(false);
  const read = vi.mocked(apiFetch)
    .mockResolvedValueOnce({ pending: true, pending_saved_changes: true })
    .mockResolvedValueOnce({ pending: false, pending_saved_changes: false });

  const { result } = renderHook(() => useWorldIndexingStatus("river", true, "owner"));
  await act(async () => {});
  expect(result.current).toBe(true);
  hidden.mockReturnValue(true);
  await act(async () => {
    fireEvent(document, new Event("visibilitychange"));
    fireEvent(window, new CustomEvent("buddy:search-source-saved", { detail: "river" }));
    await vi.advanceTimersByTimeAsync(60_000);
  });
  expect(read).toHaveBeenCalledTimes(1);

  hidden.mockReturnValue(false);
  await act(async () => {
    fireEvent(document, new Event("visibilitychange"));
    fireEvent(window, new Event("focus"));
  });
  expect(result.current).toBe(false);
  expect(read).toHaveBeenCalledTimes(2);
});
