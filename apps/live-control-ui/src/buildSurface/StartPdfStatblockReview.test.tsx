import { uploadPdfSource } from "../api/retainedPdfRegions";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { authenticatedApiFetch } from "../api/liveApi";
import { StartPdfStatblockReview } from "./StartPdfStatblockReview";

vi.mock("../api/liveApi", () => ({ authenticatedApiFetch: vi.fn() }));
afterEach(() => {
  cleanup();
  window.history.replaceState(null, "", "/");
});

const first = { source_revision_id: "srev:test", content_sha256: "a".repeat(64),
  page: 1, left: 0, top: 0, right: 0.5, bottom: 1 };
const second = { ...first, page: 2, left: 0.5, right: 1 };

it("creates a review from multiple selected source regions and guidance", async () => {
  const fetch = vi.mocked(authenticatedApiFetch);
  fetch.mockResolvedValue({ response: Response.json({ revision: 1 }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<StartPdfStatblockReview worldId="elderwyld" regions={[first, second]} onRemoveRegion={vi.fn()} />);
  fireEvent.change(screen.getByLabelText("Guidance for Buddy (optional)"), {
    target: { value: "Preserve the printed action names." },
  });
  fireEvent.click(screen.getByRole("button", { name: "Create statblock review" }));
  const link = await screen.findByRole("link", { name: "Open statblock review" });
  const id = new URL(link.getAttribute("href")!, "http://localhost").searchParams.get("pdfReview");
  expect(fetch).toHaveBeenCalledWith(
    `/api/live/agent/worlds/elderwyld/build-pdf-sources/statblock-reviews/${id}/from-regions`,
    { method: "POST", body: JSON.stringify({
      regions: [first, second], instruction: "Preserve the printed action names.", trace: true,
    }) },
  );
});

it("distinguishes same-page regions and moves focus to the remaining action", () => {
  const onRemoveRegion = vi.fn();
  const right = { ...second, page: first.page };
  const view = (regions: typeof first[]) =>
    <StartPdfStatblockReview worldId="elderwyld" prepareWholePdf={async () => [first]} regions={regions} onRemoveRegion={onRemoveRegion} />;
  const { rerender } = render(view([first, right]));
  const leftButton = screen.getByRole("button", { name: "Remove region 1 from page 1, left" });
  const rightButton = screen.getByRole("button", { name: "Remove region 2 from page 1, right" });
  fireEvent.click(leftButton);
  expect(onRemoveRegion).toHaveBeenCalledWith(first);
  rerender(view([right]));
  expect(rightButton).toHaveFocus();
  fireEvent.click(rightButton);
  expect(onRemoveRegion).toHaveBeenLastCalledWith(right);
  rerender(view([]));
  expect(screen.getByText("Extraction options")).toHaveFocus();
});

it("shows incomplete extraction details without opening or saving a review", async () => {
  const fetch = vi.mocked(authenticatedApiFetch);
  fetch.mockResolvedValue({ response: Response.json({ detail: {
    code: "pdf_statblock_extraction_incomplete", missing_details: ["Hit Points", "ability scores"],
  } }, { status: 422 }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<StartPdfStatblockReview worldId="elderwyld" regions={[first]} onRemoveRegion={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Create statblock review" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Hit Points; ability scores. (pdf_statblock_extraction_incomplete)");
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

it("explains an invalid structured response without offering a saved review", async () => {
  const fetch = vi.mocked(authenticatedApiFetch);
  fetch.mockResolvedValue({ response: Response.json({ detail: {
    code: "pdf_statblock_output_invalid",
  } }, { status: 502 }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<StartPdfStatblockReview worldId="elderwyld" regions={[first]} onRemoveRegion={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Create statblock review" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("pdf_statblock_output_invalid");
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

it.each([
  ["pdf_statblock_generation_unavailable", "could not generate a structured statblock"],
  ["pdf_statblock_ocr_unavailable", "could not read the selected regions with OCR"],
])("explains %s without offering a saved draft", async (code, message) => {
  const fetch = vi.mocked(authenticatedApiFetch);
  fetch.mockResolvedValue({ response: Response.json({ detail: {
    code,
  } }, { status: 503 }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<StartPdfStatblockReview worldId="elderwyld" regions={[first]} onRemoveRegion={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Create statblock review" }));
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(message);
  expect(alert).toHaveTextContent(code);
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

it("shows a safe unknown error code without exposing server detail", async () => {
  const fetch = vi.mocked(authenticatedApiFetch);
  fetch.mockResolvedValue({ response: Response.json({ detail: {
    code: "pdf_statblock_internal_error", message: "private server details",
  } }, { status: 500 }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  render(<StartPdfStatblockReview worldId="elderwyld" regions={[first]} onRemoveRegion={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Create statblock review" }));
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("pdf_statblock_internal_error");
  expect(alert).not.toHaveTextContent("private server details");
});

it("offers an existing review after a conflict", async () => {
  const fetch = vi.mocked(authenticatedApiFetch);
  fetch.mockResolvedValue({ response: new Response(null, { status: 409 }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  const view = (regions: typeof first[]) =>
    <StartPdfStatblockReview worldId="elderwyld" regions={regions} onRemoveRegion={vi.fn()} />;
  const { rerender } = render(view([first]));
  fireEvent.click(screen.getByRole("button", { name: "Create statblock review" }));
  const link = await screen.findByRole("link", { name: "Open existing statblock review" });
  fireEvent.click(screen.getByRole("button", { name: /Remove region/ }));
  rerender(view([]));
  expect(link).toHaveFocus();
});

it("prepares the current crop and routes directly to the saved editor", async () => {
  const fetch = vi.mocked(authenticatedApiFetch);
  fetch.mockClear();
  fetch.mockResolvedValue({ response: Response.json({ revision: 1 }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  const prepareRegions = vi.fn(async () => {
    expect(fetch).not.toHaveBeenCalled();
    return [first];
  });
  render(<StartPdfStatblockReview worldId="elderwyld" regions={[]} onRemoveRegion={vi.fn()}
    prepareRegions={prepareRegions} />);
  fireEvent.click(screen.getByRole("button", { name: "Extract statblock" }));
  const savedLink = await screen.findByRole("link", { name: "Open statblock review" });
  const restored = new URL(window.location.href);
  expect(restored.searchParams.get("world")).toBe("elderwyld");
  expect(restored.searchParams.get("pdfReview")).toBe(
    new URL(savedLink.getAttribute("href")!, restored).searchParams.get("pdfReview"),
  );
  expect(prepareRegions).toHaveBeenCalledOnce();
  expect(fetch).toHaveBeenCalledWith(expect.stringContaining("/from-regions"), {
    method: "POST", body: JSON.stringify({ regions: [first], instruction: "", trace: true }),
  });
});

it("does not rewrite the destination URL when extraction completes after navigation", async () => {
  const fetch = vi.mocked(authenticatedApiFetch);
  let finish!: (result: Awaited<ReturnType<typeof authenticatedApiFetch>>) => void;
  fetch.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  window.history.replaceState(null, "", "/build?world=elderwyld");
  render(<StartPdfStatblockReview worldId="elderwyld" regions={[]} onRemoveRegion={vi.fn()}
    prepareRegions={async () => [first]} />);
  fireEvent.click(screen.getByRole("button", { name: "Extract statblock" }));
  await Promise.resolve();
  window.history.replaceState(null, "", "/plan?world=another");
  finish({ response: Response.json({ revision: 1 }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  await screen.findByRole("link", { name: "Open statblock review" });
  expect(window.location.pathname + window.location.search).toBe("/plan?world=another");
});

it("extracts both full pages without a crop and opens the editor", async () => {
  const fetch = vi.mocked(authenticatedApiFetch);
  fetch.mockClear();
  fetch.mockResolvedValue({ response: Response.json({ revision: 1 }) } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
  const pages = [1, 2].map(page => ({ ...first, page, left: 0, top: 0, right: 1, bottom: 1 }));
  render(<StartPdfStatblockReview worldId="elderwyld" regions={[]} onRemoveRegion={vi.fn()}
    prepareWholePdf={async () => pages} />);
  fireEvent.click(screen.getByRole("button", { name: "Extract whole PDF" }));
  await screen.findByRole("link", { name: "Open statblock review" });
  expect(fetch).toHaveBeenCalledWith(expect.stringContaining("/from-regions"), {
    method: "POST", body: JSON.stringify({ regions: pages, instruction: "", trace: true, whole_pdf: true }),
  });
  expect(new URL(window.location.href).searchParams.get("pdfReview")).toBeTruthy();
});

const admission = { id: crypto.randomUUID(), createdAt: new Date().toISOString() };
const pdf = new File(["pdf"], "example.pdf");
const reply = (status: number, body: unknown) => ({
  response: Response.json(body, { status }), csrf: null, requestEpoch: 0,
});

it("shows a rejected upload before extraction and retries the same admission", async () => {
  const fetch = vi.mocked(authenticatedApiFetch).mockClear()
    .mockResolvedValueOnce(reply(422, {}))
    .mockResolvedValueOnce(reply(200, first))
    .mockResolvedValueOnce(reply(200, { revision: 1 }));
  render(<StartPdfStatblockReview worldId="world" regions={[]} onRemoveRegion={vi.fn()}
    prepareWholePdf={async () => [{ ...first, ...await uploadPdfSource("world", pdf, admission) }]} />);
  const extract = () => fireEvent.click(screen.getByRole("button", { name: "Extract whole PDF" }));
  extract();
  expect((await screen.findByRole("alert")).textContent).toContain("Export a new copy");
  expect(fetch).toHaveBeenCalledTimes(1);
  extract();
  await screen.findByRole("link", { name: "Open statblock review" });
  expect(fetch.mock.calls[1]).toEqual(fetch.mock.calls[0]);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("skips oversized uploads and accepts the exact size limit for transfer", async () => {
  const fetch = vi.mocked(authenticatedApiFetch).mockClear().mockResolvedValueOnce(reply(413, {}));
  const file = new File([], "large.pdf");
  const size = vi.spyOn(file, "size", "get").mockReturnValue(32 * 1024 * 1024 + 1);
  await expect(uploadPdfSource("world", file, admission)).rejects.toThrow("32 MB");
  expect(fetch).not.toHaveBeenCalled();
  size.mockReturnValue(32 * 1024 * 1024);
  await expect(uploadPdfSource("world", file, admission)).rejects.toThrow("32 MB");
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("keeps transport details and incomplete receipts out of review", async () => {
  vi.mocked(authenticatedApiFetch).mockRejectedValueOnce(new Error("private"))
    .mockResolvedValueOnce(reply(200, { source_revision_id: "private" }))
    .mockResolvedValueOnce(reply(403, {}));
  for (const message of ["Check your account", "Check your account", "Sign in"]) {
    await expect(uploadPdfSource("world", pdf, admission)).rejects.toThrow(message);
  }
});

it("warns about a possible save when the account changes during upload or receipt decoding", async () => {
  const changed = Object.assign(new Error("private"), { status: 401 });
  const saved = reply(200, first);
  vi.spyOn(saved.response, "json").mockRejectedValueOnce(changed);
  vi.mocked(authenticatedApiFetch).mockRejectedValueOnce(changed).mockResolvedValueOnce(saved);
  for (let attempt = 0; attempt < 2; attempt++) {
    await expect(uploadPdfSource("world", pdf, admission)).rejects.toThrow("World library before retrying");
  }
});

it("passes the trace only to its original World and review and clears it on access change", async () => {
  const {claimReviewTrace,passReviewTrace} = await import("./pdfReviewDiagnostics")
  const {getNativeGraphAccessGeneration,NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT} = await import("../api/liveTransport")
  const record = {schema:"buddy_operation_trace_v1" as const,world_id:"demo",operation:"Statblock extraction · one",calls:[],gaps:[],outcome:"Result"}
  passReviewTrace(record,getNativeGraphAccessGeneration())
  expect(claimReviewTrace("other","one")).toBeUndefined()
  expect(claimReviewTrace("demo","two")).toBeUndefined()
  expect(claimReviewTrace("demo","one")).toBe(record)
  expect(claimReviewTrace("demo","one")).toBeUndefined()
  passReviewTrace(record,getNativeGraphAccessGeneration())
  const transition = new PopStateEvent("popstate")
  passReviewTrace(record,getNativeGraphAccessGeneration(),transition)
  window.dispatchEvent(transition)
  window.dispatchEvent(new PopStateEvent("popstate"))
  expect(claimReviewTrace("demo","one")).toBeUndefined()
  passReviewTrace(record,getNativeGraphAccessGeneration())
  window.dispatchEvent(new Event(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT))
  expect(claimReviewTrace("demo","one")).toBeUndefined()
})
