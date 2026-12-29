import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { apiFetch } from "../api/liveTransport";
import { WorldIndexingStatus } from "./WorldIndexingStatus";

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

  await act(async () => { render(<WorldIndexingStatus worldId="river/world" />); });
  expect(screen.queryByText("Indexing saved pages and recaps…")).toBeNull();
  expect(read).toHaveBeenCalledWith(
    "/api/live/agent/worlds/river%2Fworld/search-publication",
    expect.objectContaining({ cache: "no-store" }),
  );

  await act(async () => { fireEvent(window, new CustomEvent("buddy:document-saved")); });
  expect(screen.getByRole("status")).toHaveTextContent("Indexing saved pages and recaps…");

  await act(async () => vi.advanceTimersByTimeAsync(5_000));
  expect(screen.queryByText("Indexing saved pages and recaps…")).toBeNull();
  await act(async () => vi.advanceTimersByTimeAsync(10_000));
  expect(read).toHaveBeenCalledTimes(3);
});

it("discards a status read when leaving its World", async () => {
  let complete: ((value: { pending: boolean }) => void) | undefined;
  const read = vi.mocked(apiFetch)
    .mockImplementationOnce(() => new Promise(resolve => { complete = resolve; }))
    .mockResolvedValueOnce({ pending: false });

  const view = render(<WorldIndexingStatus worldId="river" />);
  const originalSignal = read.mock.calls[0]?.[1]?.signal;
  await act(async () => view.rerender(<WorldIndexingStatus worldId="other" />));
  expect(originalSignal?.aborted).toBe(true);
  await act(async () => complete?.({ pending: true }));
  expect(screen.queryByText("Indexing saved pages and recaps…")).toBeNull();
});

it("checks after saving without opening a local session on mount", async () => {
  const read = vi.mocked(apiFetch).mockResolvedValueOnce({ pending: true });
  render(<WorldIndexingStatus worldId="river" checkOnMount={false} />);
  expect(read).not.toHaveBeenCalled();
  await act(async () => { fireEvent(window, new CustomEvent("buddy:document-saved")); });
  expect(screen.getByRole("status")).toHaveTextContent("Indexing saved pages and recaps…");
});
