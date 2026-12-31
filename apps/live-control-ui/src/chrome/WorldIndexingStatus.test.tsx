import { act, fireEvent, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "../api/liveTransport";
import { useWorldIndexingStatus } from "./useWorldIndexingStatus";

vi.mock("../api/liveTransport", () => ({ apiFetch: vi.fn() }));

afterEach(() => {
  vi.clearAllMocks();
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

  await act(async () => { fireEvent(window, new CustomEvent("buddy:document-saved")); });
  expect(result.current).toBe(true);

  await act(async () => vi.advanceTimersByTimeAsync(5_000));
  expect(result.current).toBe(false);
  await act(async () => vi.advanceTimersByTimeAsync(10_000));
  expect(read).toHaveBeenCalledTimes(3);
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
  await act(async () => { fireEvent(window, new CustomEvent("buddy:document-saved")); });
  expect(result.current).toBe(true);
});
